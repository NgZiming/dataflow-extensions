import time

import pandas as pd

from dataflow import get_logger
from dataflow.core import OperatorABC
from dataflow.utils.registry import OPERATOR_REGISTRY
from dataflow.utils.storage import DataFlowStorage
from dataflow.utils.s3_plugin import MediaStorage

from mineru_vl_utils.vlm_client.http_client import HttpVlmClient
from mineru_vl_utils import MinerUClient
from PIL import Image
from tqdm import tqdm

from concurrent.futures import ThreadPoolExecutor
from io import BytesIO


@OPERATOR_REGISTRY.register()
class MinerULayout(OperatorABC):
    def __init__(self, media_storage: MediaStorage, max_workers: int):
        self.logger = get_logger()
        self.logger.info(f"Initializing {self.__class__.__name__}")
        self.media_storage = media_storage
        self.max_workers = max_workers
        self.tpe = ThreadPoolExecutor(max_workers=32)
        self._client = MinerUClient(
            "http-client",
            server_url="http://app-a392c631acce4af7921577f9efc322de.ns-devsft-3460edd0.svc.cluster.local:8000/",
            model_name="/data/share/models/MinerU2.5-2509-1.2B",
            max_concurrency=self.max_workers,
            executor=self.tpe,
        )

    @staticmethod
    def get_desc(lang: str = "zh"):
        return "MinerU Layout"

    def _get_img(self, x: dict) -> Image.Image:
        img_bs = self.media_storage.read_media_bytes(x[self.input_key])
        img = Image.open(BytesIO(img_bs))
        return img

    def _get_imgs(self, xs: list[dict]):
        st = time.time()
        imgs: list[Image.Image] = list(self.tpe.map(self._get_img, xs))
        self.logger.debug(f"downloads imgs in {time.time() - st}s")
        return imgs

    def _send_layout_request(self, xs: list[dict]) -> list[dict]:
        imgs = self._get_imgs(xs)
        retries = 0
        while True:
            try:
                for x, res in zip(xs, self._client.batch_layout_detect(imgs)):
                    x[self.output_key] = res
                return xs
            except:
                retries += 1
                if retries == 3:
                    self.logger.exception(f"predict layout failed")
                    break
        for x in xs:
            x[self.output_key] = "error"
        return xs

    def run(self, storage: DataFlowStorage, input_key: str, output_key: str) -> str:
        self.input_key = input_key
        self.output_key = output_key

        df: pd.DataFrame = storage.read("dataframe")
        df_d: list[dict] = df.to_dict("records")
        rtn: list[dict] = []

        bar = tqdm(total=len(df_d))
        for i in range(0, len(df_d), self.max_workers):
            st = i
            ed = st + self.max_workers
            data = df_d[st:ed]
            res = self._send_layout_request(data)
            rtn.extend(res)
            bar.update(len(data))

        rtn = [x for x in rtn if self.output_key in x and x[self.output_key] != "error"]

        new_df = pd.DataFrame(rtn)
        storage.write(new_df)

        return output_key
