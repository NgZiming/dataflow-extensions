import time
import os

import pandas as pd

from dataflow import get_logger
from dataflow.core import OperatorABC
from dataflow.utils.registry import OPERATOR_REGISTRY
from dataflow.utils.storage import DataFlowStorage
from dataflow.utils.s3_plugin import MediaStorage

from mineru_vl_utils import MinerUClient
from PIL import Image
from tqdm import tqdm

from multiprocess.pool import Pool
from io import BytesIO


@OPERATOR_REGISTRY.register()
class MinerULayout(OperatorABC):
    def __init__(self, media_storage: MediaStorage, max_workers: int):
        self.logger = get_logger()
        self.logger.info(f"Initializing {self.__class__.__name__}")
        self.media_storage = media_storage
        self.max_workers = max_workers

    def initialize_worker(self):
        global mineru_client
        mineru_client = MinerUClient(
            "http-client",
            server_url="http://app-a392c631acce4af7921577f9efc322de.ns-devsft-3460edd0.svc.cluster.local:8000/",
            model_name="/data/share/models/MinerU2.5-2509-1.2B",
        )
        self.logger.info(f"Worker process {os.getpid()} initialized")

    @staticmethod
    def get_desc(lang: str = "zh"):
        return "MinerU Layout"

    def _get_img(self, x: dict) -> Image.Image:
        img_bs = self.media_storage.read_media_bytes(x[self.input_key])
        img = Image.open(BytesIO(img_bs))
        return img

    def _send_layout_request(self, x: dict) -> dict:
        img = self._get_img(x)
        # retries = 0
        while True:
            try:
                res = mineru_client.batch_layout_detect([img])[0]
                x[self.output_key] = res
                return x
            except:
                # retries += 1
                # if retries == 3:
                #     self.logger.exception(f"predict layout failed {x[self.input_key]}")
                #     break
                pass
        # x[self.output_key] = "error"
        # return x

    def run(self, storage: DataFlowStorage, input_key: str, output_key: str) -> str:
        self.input_key = input_key
        self.output_key = output_key

        df: pd.DataFrame = storage.read("dataframe")
        df_d: list[dict] = df.to_dict("records")
        rtn: list[dict] = []

        with Pool(self.max_workers, initializer=self.initialize_worker) as p:
            for x in tqdm(
                p.imap(self._send_layout_request, df_d),
                total=len(df_d),
                desc="Generating: ",
            ):
                rtn.append(x)

        rtn = [x for x in rtn if self.output_key in x and x[self.output_key] != "error"]

        new_df = pd.DataFrame(rtn)
        storage.write(new_df)

        return output_key
