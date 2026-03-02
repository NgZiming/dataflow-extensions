import os

# from dataflow.pipeline.Pipeline import StreamBatchedPipelineABC
from dataflow.pipeline.plugin import S3CacheStorage

# from dataflow.utils.s3_plugin import S3JsonlStorage, get_s3_client, list_s3_objects_detailed

# from dataflow_extensions.operators.core.copy import CopyOP

# class RepartitionPipeline(StreamBatchedPipelineABC):
#     def __init__(self):
#         self.cache_storage = S3CacheStorage(
#             "http://aoss-internal.cn-sh-01.sensecoreapi-oss.cn/",
#             os.environ.get("AK", ""),
#             os.environ.get("SK", ""),
#             "s3://pedia-doc-ai/wuziming/seal-clean-flow/v4/_PROGRESS",
#         )
#         super().__init__(self.cache_storage)

#         client = get_s3_client(ß
#             "http://aoss-internal.cn-sh-01.sensecoreapi-oss.cn/",
#             os.environ.get("AK", ""),
#             os.environ.get("SK", ""),
#         )
#         data_paths: list[str] = []
#         for x, _ in list_s3_objects_detailed(
#             client, "s3://pedia-doc-ai/wuziming/seal-clean-flow/v2/00000001/"
#         ):
#             data_paths.append(x)
#         data_paths = data_paths[:(len(data_paths) // 100) * 100]
#         print(len(data_paths))

#         self.storage = S3JsonlStorage(
#             "http://aoss-internal.cn-sh-01.sensecoreapi-oss.cn/",
#             os.environ.get("AK", ""),
#             os.environ.get("SK", ""),
#             data_paths,
#             "s3://pedia-doc-ai/wuziming/seal-clean-flow/v4/",
#         )

#         self.op1 = CopyOP()

#     def forward(self):
#         self.op1.run(self.storage.step())


def main():
    cache_storage = S3CacheStorage(
        "http://aoss-internal.cn-sh-01.sensecoreapi-oss.cn/",
        os.environ.get("AK", ""),
        os.environ.get("SK", ""),
        "s3://pedia-doc-ai/wuziming/seal-clean-flow/v4/_PROGRESS",
    )
    cache_storage.record_steps(0, 11, 100_000)
    # pipeline = RepartitionPipeline()
    # pipeline.compile()
    # pipeline.forward(batch_size=100_000)


if __name__ == "__main__":
    main()
