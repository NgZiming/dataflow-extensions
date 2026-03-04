import pandas as pd
import requests

from dataflow import get_logger
from dataflow.core import OperatorABC
from dataflow.utils.registry import OPERATOR_REGISTRY
from dataflow.utils.storage import DataFlowStorage
from dataflow.utils.s3_plugin import MediaStorage

from tqdm import tqdm

from concurrent.futures import ThreadPoolExecutor
from io import BytesIO


def send_image_bytes(url: str, img_bytes: bytes, filename: str):
    # Wrap bytes in a file-like object
    files = {"file": (filename, BytesIO(img_bytes), "image/jpeg")}

    response = requests.post(url, files=files)

    if response.status_code == 200:
        return response.json()
    else:
        raise Exception(f"Server Error: {response.text}")


@OPERATOR_REGISTRY.register()
class PaddleLayout(OperatorABC):
    def __init__(self, media_storage: MediaStorage, max_workers: int):
        self.logger = get_logger()
        self.logger.info(f"Initializing {self.__class__.__name__}")
        self.media_storage = media_storage
        self.max_workers = max_workers
        self.tpe = ThreadPoolExecutor(max_workers=max_workers)

    @staticmethod
    def get_desc(lang: str = "zh"):
        return "Paddle Layout"

    def _get_img_bytes(self, x: dict) -> bytes:
        img_bs = self.media_storage.read_media_bytes(x[self.input_key])
        return img_bs

    def _handle_one(self, x: dict) -> dict:
        img_bs = self._get_img_bytes(x)
        # retries = 0
        while True:
            try:
                resp = send_image_bytes(
                    "http://app-ab8020a6b47e4be6bcf0cf1bd02629ef.ns-devsft-3460edd0.svc.cluster.local:8000/detect-layout",
                    img_bs,
                    x[self.input_key],
                )
                x[self.output_key] = resp["layout"]
                break
            except:
                # retries += 1
                # if retries == 3:
                #     self.logger.exception(f"predict layout failed {x[self.input_key]}")
                #     x[self.output_key] = "error"
                #     break
                pass
        return x

    def run(self, storage: DataFlowStorage, input_key: str, output_key: str) -> str:
        self.input_key = input_key
        self.output_key = output_key

        df: pd.DataFrame = storage.read("dataframe")
        df_d: list[dict] = df.to_dict("records")
        rtn = list(tqdm(self.tpe.map(self._handle_one, df_d), total=len(df_d)))
        rtn = [x for x in rtn if self.output_key in x and x[self.output_key] != "error"]

        new_df = pd.DataFrame(rtn)
        storage.write(new_df)

        return output_key


if __name__ == "__main__":
    import os

    from dataflow.utils.s3_plugin import get_s3_client, read_s3_bytes

    s3_ak = os.environ["AK"]
    s3_sk = os.environ["SK"]
    s3_ep = os.environ["EP"]

    client = get_s3_client(s3_ep, s3_ak, s3_sk)

    p = "s3://pedia-doc-ai/wuziming/datasets/CDLA_DATASET/train/train_0006.jpg"
    d = send_image_bytes(
        "http://app-ab8020a6b47e4be6bcf0cf1bd02629ef.ns-devsft-3460edd0.svc.cluster.local:8000/detect-layout",
        read_s3_bytes(client, p),
        p,
    )
    print(d)
