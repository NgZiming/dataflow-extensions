import os
import math

import cv2
import numpy as np
import pandas as pd

from io import BytesIO
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

from dataflow import get_logger
from dataflow.core import OperatorABC
from dataflow.utils.registry import OPERATOR_REGISTRY
from dataflow.utils.storage import DataFlowStorage
from dataflow.utils.s3_plugin import MediaStorage

from tqdm import tqdm
from PIL import Image


@dataclass
class ImageSize:
    height: int
    width: int


@dataclass
class LayoutBox:
    type: str
    bbox2d: list[int | float]


@dataclass
class Layout:
    image: Image.Image
    image_size: ImageSize
    boxes: list[LayoutBox]


FOREGROUND_TYPE = {"image", "chart"}
BENCH_SIZE = ImageSize(height=1036, width=1036)


def max_box(
    b1: LayoutBox,
    b2: LayoutBox,
) -> LayoutBox:
    return LayoutBox(
        type=b1.type,
        bbox2d=[
            min(b1.bbox2d[0], b2.bbox2d[0]),
            min(b1.bbox2d[1], b2.bbox2d[1]),
            max(b1.bbox2d[2], b2.bbox2d[2]),
            max(b1.bbox2d[3], b2.bbox2d[3]),
        ],
    )


def min_box(
    b1: LayoutBox,
    b2: LayoutBox,
) -> LayoutBox:
    return LayoutBox(
        type=b1.type,
        bbox2d=[
            max(b1.bbox2d[0], b2.bbox2d[0]),
            max(b1.bbox2d[1], b2.bbox2d[1]),
            min(b1.bbox2d[2], b2.bbox2d[2]),
            min(b1.bbox2d[3], b2.bbox2d[3]),
        ],
    )


def area(box: LayoutBox) -> int | float:
    if box.bbox2d[2] >= box.bbox2d[0] and box.bbox2d[3] >= box.bbox2d[1]:
        return (box.bbox2d[2] - box.bbox2d[0]) * (box.bbox2d[3] - box.bbox2d[1])
    return 0


def iou(
    b1: LayoutBox,
    b2: LayoutBox,
) -> int | float:
    max_area = area(max_box(b1, b2))
    if max_area <= 0:
        return 0
    min_area = area(min_box(b1, b2))
    return min_area / max_area


def resize_box(
    box: LayoutBox,
    old: ImageSize,
    new: ImageSize = BENCH_SIZE,
) -> LayoutBox:
    a, b, c, d = box.bbox2d
    a = math.floor(a * new.width / old.width)
    b = math.floor(b * new.height / old.height)
    c = math.ceil(c * new.width / old.width)
    d = math.ceil(d * new.height / old.height)

    return LayoutBox(type=box.type, bbox2d=[a, b, c, d])


@OPERATOR_REGISTRY.register()
class PIOU(OperatorABC):
    def __init__(self, media_storage: MediaStorage):
        self.logger = get_logger()
        self.media_storage = media_storage
        self.tpe = ThreadPoolExecutor((os.cpu_count() or 8) * 25)

    def evaluate_one(self, gt: Layout, pred: Layout, label_class: str) -> float:
        pred_boexs: list[LayoutBox] = [
            resize_box(
                box,
                pred.image_size,
            )
            for box in pred.boxes
            if box.type == label_class
            and 0 <= box.bbox2d[0] < box.bbox2d[2] <= pred.image_size.width
            and 0 <= box.bbox2d[1] < box.bbox2d[3] <= pred.image_size.height
            and len(box.bbox2d) == 4
        ]

        gt_boxes: list[LayoutBox] = [
            resize_box(
                box,
                gt.image_size,
            )
            for box in gt.boxes
            if box.type == label_class
            and 0 <= box.bbox2d[0] < box.bbox2d[2] <= gt.image_size.width
            and 0 <= box.bbox2d[1] < box.bbox2d[3] <= gt.image_size.height
            and len(box.bbox2d) == 4
        ]

        if len(gt_boxes) == 0 and len(pred_boexs) == 0:
            return -1

        image = np.asarray(gt.image)
        if BENCH_SIZE.height * BENCH_SIZE.width > image.shape[0] * image.shape[1]:
            image = cv2.resize(
                image,
                (BENCH_SIZE.width, BENCH_SIZE.height),
                interpolation=cv2.INTER_CUBIC,
            )
        elif BENCH_SIZE.height * BENCH_SIZE.width < image.shape[0] * image.shape[1]:
            image = cv2.resize(
                image,
                (BENCH_SIZE.width, BENCH_SIZE.height),
                interpolation=cv2.INTER_LANCZOS4,
            )

        iou, _ = compute_page_iou(image, gt_boxes, pred_boexs)
        return float(iou)

    def table_f1(self, gt: Layout, pred: Layout) -> tuple[float, float]:
        gt_tables = [
            resize_box(x, gt.image_size) for x in gt.boxes if x.type == "table"
        ]
        pred_tables = [
            resize_box(x, pred.image_size) for x in pred.boxes if x.type == "table"
        ]

        if len(gt_tables) == 0 and len(pred_tables) == 0:
            return -1, -1

        tp_area = 0.0
        fp_area = 0.0
        fn_area = 0.0

        for gt_table in gt_tables:
            max_iou: int | float = 0.0
            match_table = None
            for pred_table in pred_tables:
                iou_float = iou(gt_table, pred_table)
                if iou_float > max_iou:
                    max_iou = iou_float
                    match_table = pred_table
            if not match_table:
                fn_area += area(gt_table)
            if match_table:
                match_area = area(min_box(gt_table, match_table))
                tp_area += match_area
                fn_area += area(gt_table) - match_area
                fp_area += area(match_table) - match_area
                pred_tables.remove(match_table)

        for pred_table in pred_tables:
            fp_area += area(pred_table)

        recall = 0
        if tp_area + fn_area > 0:
            recall = tp_area / (tp_area + fn_area)

        precision = 0
        if tp_area + fp_area > 0:
            precision = tp_area / (tp_area + fp_area)

        return recall, precision

    def _get_img(self, x: dict) -> Image.Image:
        img_bs = self.media_storage.read_media_bytes(x[self.image_key])
        img = Image.open(BytesIO(img_bs))
        return img

    def _handle_one(self, x: dict) -> dict:
        img = self._get_img(x)
        mineru_layout = mineru_to_layout(x[self.mineru_layout], img)
        paddle_layout = paddle_to_layout(x[self.paddle_layout], img)
        x[self.output_key] = {}
        for label_class in [
            "text",
            "equation",
            "image",
            "page_margins",
        ]:
            x[self.output_key][label_class] = self.evaluate_one(
                mineru_layout,
                paddle_layout,
                label_class,
            )
        table_recall, table_precison = self.table_f1(mineru_layout, paddle_layout)
        x[self.output_key]["table"] = {
            "table_recall": table_recall,
            "table_precison": table_precison,
            "piou": self.evaluate_one(
                mineru_layout,
                paddle_layout,
                "table",
            ),
        }
        keys = list(x.keys())
        for key in keys:
            if key not in [
                self.output_key,
                self.image_key,
                self.mineru_layout,
                self.paddle_layout,
            ]:
                x.pop(key, None)
        return x

    def run(
        self,
        storage: DataFlowStorage,
        input_image_key: str,
        input_mineru_layout_key: str,
        input_paddle_layout_key: str,
        output_key: str,
    ):
        self.output_key = output_key

        self.image_key = input_image_key
        self.mineru_layout = input_mineru_layout_key
        self.paddle_layout = input_paddle_layout_key

        df: pd.DataFrame = storage.read("dataframe")
        df_d: list[dict] = df.to_dict("records")
        rtn = list(tqdm(self.tpe.map(self._handle_one, df_d), total=len(df_d)))

        new_df = pd.DataFrame(rtn)
        storage.write(new_df)

        return output_key


def mineru_to_layout(d: list[dict], img: Image.Image) -> Layout:
    type_mapping = {
        "FOOTER": "page_margins",
        "HEADER": "page_margins",
        "IMAGE": "image",
        "PAGE_FOOTNOTE": "page_margins",
        "PAGE_NUMBER": "page_margins",
        "TABLE": "table",
        "TITLE": "text",
        "UNKNOWN": "null",
        "ALGORITHM": "text",
        "ASIDE_TEXT": "page_margins",
        "CODE_CAPTION": "text",
        "CODE": "text",
        "EQUATION_BLOCK": "null",
        "EQUATION": "equation",
        "IMAGE_CAPTION": "text",
        "IMAGE_FOOTNOTE": "text",
        "LIST": "null",
        "PHONETIC": "text",
        "REF_TEXT": "text",
        "TABLE_CAPTION": "text",
        "TABLE_FOOTNOTE": "text",
        "TEXT": "text",
    }

    boxes: list[LayoutBox] = []
    for x in d:
        t = type_mapping[x["type"].upper()]
        if t == "null":
            continue

        x1, y1, x2, y2 = x["bbox"]
        x1 *= img.width
        y1 *= img.height
        x2 *= img.width
        y2 *= img.height
        boxes.append(LayoutBox(type=t, bbox2d=[x1, y1, x2, y2]))

    return Layout(
        image=img,
        image_size=ImageSize(height=img.height, width=img.width),
        boxes=boxes,
    )


def paddle_to_layout(d: list[dict], img: Image.Image) -> Layout:
    type_mapping = {
        "abstract": "text",
        "algorithm": "text",
        "aside_text": "page_margins",
        "chart": "image",
        "content": "text",
        "display_formula": "equation",
        "doc_title": "text",
        "figure_title": "text",
        "footer_image": "page_margins",
        "footer": "page_margins",
        "footnote": "page_margins",
        "formula_number": "text",
        "header_image": "page_margins",
        "header": "page_margins",
        "image": "image",
        "inline_formula": "text",
        "number": "page_margins",
        "paragraph_title": "text",
        "reference_content": "null",
        "reference": "text",
        "seal": "image",
        "table": "table",
        "text": "text",
        "vertical_text": "text",
        "vision_footnote": "text",
    }
    boxes: list[LayoutBox] = []
    for x in d:
        t = type_mapping[x["label"]]
        if t == "null":
            continue

        x1, y1, x2, y2 = x["coordinate"]
        boxes.append(LayoutBox(type=t, bbox2d=[x1, y1, x2, y2]))
    return Layout(
        image=img,
        image_size=ImageSize(height=img.height, width=img.width),
        boxes=boxes,
    )


# compute_page_iou的两个依赖函数
def to_pixel_coords(bbox, W, H):
    x1, y1, x2, y2 = bbox
    # 如果是相对值 (0~1)
    if x2 <= 1 and y2 <= 1:
        x1, x2 = int(x1 * W), int(x2 * W)
        y1, y2 = int(y1 * H), int(y2 * H)
    else:  # 已经是像素值
        x1, x2 = int(x1), int(x2)
        y1, y2 = int(y1), int(y2)
    # 防止越界
    x1, y1 = max(0, x1), max(0, y1)
    x2, y2 = min(W, x2), min(H, y2)
    return x1, y1, x2, y2


def build_mask_and_cover(bboxes, mask, image, W, H):
    #
    for bbox in bboxes:
        x1, y1, x2, y2 = to_pixel_coords(bbox, W, H)
        patch = image[y1:y2, x1:x2, :]  # (h, w, 3)

        if patch.size == 0:
            continue

        # 提取边界像素
        border_pixels = np.concatenate(
            [
                patch[0, :, :],
                patch[-1, :, :],  # 上下边界
                patch[:, 0, :],
                patch[:, -1, :],  # 左右边界
            ],
            axis=0,
        )

        border_mean = np.mean(border_pixels, axis=0)  # (3,)
        inner_mean = np.mean(patch, axis=(0, 1))  # (3,)

        # 判断边界浅/深: 用三通道平均亮度
        # border_mean: 形如 [R, G, B]
        border_brightness = (
            0.299 * border_mean[0] + 0.587 * border_mean[1] + 0.114 * border_mean[2]
        )
        inner_brightness = np.mean(inner_mean)

        if border_brightness > 128:  # 边界浅色
            # 在所有通道都小于均值的地方保留
            local_mask = np.all(patch < inner_mean, axis=-1)
        else:  # 边界深色
            # 在所有通道都大于均值的地方保留
            local_mask = np.all(patch > inner_mean, axis=-1)

        # 更新  mask
        # cover[y1:y2, x1:x2][local_mask] += 1
        mask[y1:y2, x1:x2] |= local_mask


def compute_page_iou(
    image: np.ndarray, blocks_a: list[LayoutBox], blocks_b: list[LayoutBox]
) -> tuple[np.float64, np.ndarray]:
    """
    image: numpy array (H, W, 3) 或 (H, W)
    bboxes_a, bboxes_b: list of [x1, y1, x2, y2]
    mode: "gray" 或 "rgb"
    """

    bboxes_a = [b.bbox2d for b in blocks_a]
    bboxes_b = [b.bbox2d for b in blocks_b]

    if len(image.shape) == 2:  # 灰度图转RGB
        image = np.stack([image] * 3, axis=-1)

    H, W, _ = image.shape
    cover_a = np.zeros((H, W), dtype=np.int32)
    cover_b = np.zeros((H, W), dtype=np.int32)
    mask_b = np.zeros((H, W), dtype=bool)

    # ---- Step 2: 分别构建 A 和 B ---
    bboxes_b_ = [
        b.bbox2d
        for b in blocks_b
        if b.type not in FOREGROUND_TYPE and b.type != "table"
    ]
    bboxes_a_ = [
        b.bbox2d
        for b in blocks_a
        if b.type not in FOREGROUND_TYPE and b.type != "table"
    ]

    build_mask_and_cover(bboxes_b_, mask_b, image, W, H)
    build_mask_and_cover(bboxes_a_, mask_b, image, W, H)

    # ---- Step 3: 计算 recall ----
    for b in blocks_a + blocks_b:
        if b.type in FOREGROUND_TYPE:
            bbox = b.bbox2d
            # print(b.bbox2d)
            x1, y1, x2, y2 = to_pixel_coords(bbox, W, H)
            # print(x1, y1, x2, y2)

            # 初始化 block_mask 为 True
            block_mask = np.ones((y2 - y1, x2 - x1), dtype=bool)

            # 排除几乎全白 RGB 区域
            region = image[y1:y2, x1:x2]  # HWC
            if region.ndim == 3 and region.shape[2] == 3:
                bright_mask = (
                    (region[:, :, 0] > 245)
                    & (region[:, :, 1] > 245)
                    & (region[:, :, 2] > 245)
                )
                block_mask[bright_mask] = False

            # 只添加非全白区域到 effective_mask
            mask_b[y1:y2, x1:x2] |= block_mask

        if b.type in ["table"]:
            bbox = b.bbox2d
            # print(b.bbox2d)
            x1, y1, x2, y2 = to_pixel_coords(bbox, W, H)
            # print(x1, y1, x2, y2)

            # 初始化 block_mask 为 True
            block_mask = np.ones((y2 - y1, x2 - x1), dtype=bool)

            # 只添加非全白区域到 effective_mask
            mask_b[y1:y2, x1:x2] |= block_mask

    for bbox in bboxes_a:
        x1, y1, x2, y2 = to_pixel_coords(bbox, W, H)
        cover_a[y1:y2, x1:x2] += 1

    for bbox in bboxes_b:
        x1, y1, x2, y2 = to_pixel_coords(bbox, W, H)
        cover_b[y1:y2, x1:x2] += 1

    denominator = np.sum(np.maximum(cover_a[mask_b], cover_b[mask_b]))
    iou = (
        np.sum(np.minimum(cover_a[mask_b], cover_b[mask_b])) / denominator
        if denominator > 0
        else 0.0
    )
    return iou, mask_b


if __name__ == "__main__":
    from dataflow.utils.s3_plugin import S3MediaStorage

    s3_ak = os.environ["AK"]
    s3_sk = os.environ["SK"]
    s3_ep = os.environ["EP"]

    media_storage = S3MediaStorage(s3_ep, s3_ak, s3_sk)
    x = PIOU(media_storage)
    x.output_key = "piou"
    x.image_key = "image"
    x.mineru_layout = "mineru_layout"
    x.paddle_layout = "paddle_layout"
    res = x._handle_one(
        {
            "image": "s3://pedia-doc-ai/wuziming/datasets/CDLA_DATASET/train/train_0006.jpg",
            "mineru_layout": [
                {
                    "type": "header",
                    "bbox": [0.834, 0.065, 0.915, 0.092],
                    "angle": 0,
                    "content": None,
                },
                {
                    "type": "title",
                    "bbox": [0.097, 0.166, 0.453, 0.183],
                    "angle": 0,
                    "content": None,
                },
                {
                    "type": "text",
                    "bbox": [0.097, 0.197, 0.495, 0.387],
                    "angle": 0,
                    "content": None,
                },
                {
                    "type": "text",
                    "bbox": [0.097, 0.392, 0.495, 0.733],
                    "angle": 0,
                    "content": None,
                },
                {
                    "type": "text",
                    "bbox": [0.097, 0.739, 0.495, 0.885],
                    "angle": 0,
                    "content": None,
                },
                {
                    "type": "text",
                    "bbox": [0.518, 0.176, 0.916, 0.214],
                    "angle": 0,
                    "content": None,
                },
                {
                    "type": "title",
                    "bbox": [0.52, 0.23, 0.856, 0.248],
                    "angle": 0,
                    "content": None,
                },
                {
                    "type": "text",
                    "bbox": [0.519, 0.262, 0.917, 0.387],
                    "angle": 0,
                    "content": None,
                },
                {
                    "type": "text",
                    "bbox": [0.519, 0.392, 0.917, 0.494],
                    "angle": 0,
                    "content": None,
                },
                {
                    "type": "text",
                    "bbox": [0.519, 0.501, 0.917, 0.603],
                    "angle": 0,
                    "content": None,
                },
                {
                    "type": "text",
                    "bbox": [0.519, 0.609, 0.917, 0.755],
                    "angle": 0,
                    "content": None,
                },
                {
                    "type": "text",
                    "bbox": [0.519, 0.76, 0.917, 0.885],
                    "angle": 0,
                    "content": None,
                },
                {
                    "type": "footer",
                    "bbox": [0.711, 0.943, 0.868, 0.956],
                    "angle": 0,
                    "content": None,
                },
                {
                    "type": "page_number",
                    "bbox": [0.882, 0.941, 0.915, 0.957],
                    "angle": 0,
                    "content": None,
                },
                {
                    "type": "footer",
                    "bbox": [0.03, 0.963, 0.836, 0.979],
                    "angle": 0,
                    "content": None,
                },
            ],
            "paddle_layout": [
                {
                    "cls_id": 12,
                    "label": "header",
                    "score": 0.8544611930847168,
                    "coordinate": [863, 92, 949, 130],
                    "order": None,
                    "polygon_points": [
                        [863.0, 92.0],
                        [949.0, 92.0],
                        [949.0, 130.0],
                        [863.0, 130.0],
                    ],
                },
                {
                    "cls_id": 17,
                    "label": "paragraph_title",
                    "score": 0.868114709854126,
                    "coordinate": [98, 233, 472, 258],
                    "order": 1,
                    "polygon_points": [
                        [98.0, 233.0],
                        [472.0, 233.0],
                        [472.0, 258.0],
                        [98.0, 258.0],
                    ],
                },
                {
                    "cls_id": 22,
                    "label": "text",
                    "score": 0.9656046032905579,
                    "coordinate": [97, 277, 515, 544],
                    "order": 2,
                    "polygon_points": [
                        [97.0, 277.0],
                        [515.0, 277.0],
                        [515.0, 544.0],
                        [97.0, 544.0],
                    ],
                },
                {
                    "cls_id": 22,
                    "label": "text",
                    "score": 0.9694110155105591,
                    "coordinate": [98, 550, 515, 1029],
                    "order": 3,
                    "polygon_points": [
                        [98.0, 550.0],
                        [515.0, 550.0],
                        [515.0, 1029.0],
                        [98.0, 1029.0],
                    ],
                },
                {
                    "cls_id": 22,
                    "label": "text",
                    "score": 0.9632710218429565,
                    "coordinate": [98, 1035, 515, 1242],
                    "order": 4,
                    "polygon_points": [
                        [98.0, 1035.0],
                        [515.0, 1035.0],
                        [515.0, 1242.0],
                        [98.0, 1242.0],
                    ],
                },
                {
                    "cls_id": 22,
                    "label": "text",
                    "score": 0.9173201322555542,
                    "coordinate": [534, 248, 951, 301],
                    "order": 5,
                    "polygon_points": [
                        [534.0, 248.0],
                        [951.0, 248.0],
                        [951.0, 301.0],
                        [534.0, 301.0],
                    ],
                },
                {
                    "cls_id": 17,
                    "label": "paragraph_title",
                    "score": 0.8811731338500977,
                    "coordinate": [535, 323, 889, 349],
                    "order": 6,
                    "polygon_points": [
                        [535.0, 323.0],
                        [889.0, 323.0],
                        [889.0, 349.0],
                        [535.0, 349.0],
                    ],
                },
                {
                    "cls_id": 22,
                    "label": "text",
                    "score": 0.9585485458374023,
                    "coordinate": [534, 368, 952, 544],
                    "order": 7,
                    "polygon_points": [
                        [534.0, 368.0],
                        [952.0, 368.0],
                        [952.0, 544.0],
                        [534.0, 544.0],
                    ],
                },
                {
                    "cls_id": 22,
                    "label": "text",
                    "score": 0.9564800262451172,
                    "coordinate": [534, 550, 952, 695],
                    "order": 8,
                    "polygon_points": [
                        [534.0, 550.0],
                        [952.0, 550.0],
                        [952.0, 695.0],
                        [534.0, 695.0],
                    ],
                },
                {
                    "cls_id": 22,
                    "label": "text",
                    "score": 0.9570798873901367,
                    "coordinate": [534, 702, 951, 847],
                    "order": 9,
                    "polygon_points": [
                        [534.0, 702.0],
                        [951.0, 702.0],
                        [951.0, 847.0],
                        [534.0, 847.0],
                    ],
                },
                {
                    "cls_id": 22,
                    "label": "text",
                    "score": 0.9627726078033447,
                    "coordinate": [534, 854, 951, 1059],
                    "order": 10,
                    "polygon_points": [
                        [534.0, 854.0],
                        [951.0, 854.0],
                        [951.0, 1059.0],
                        [534.0, 1059.0],
                    ],
                },
                {
                    "cls_id": 22,
                    "label": "text",
                    "score": 0.9628361463546753,
                    "coordinate": [534, 1066, 952, 1242],
                    "order": 11,
                    "polygon_points": [
                        [534.0, 1066.0],
                        [952.0, 1066.0],
                        [952.0, 1242.0],
                        [534.0, 1242.0],
                    ],
                },
                {
                    "cls_id": 8,
                    "label": "footer",
                    "score": 0.8135589361190796,
                    "coordinate": [736, 1321, 902, 1340],
                    "order": None,
                    "polygon_points": [
                        [735.9999389648438, 1320.9998779296875],
                        [900.9999389648438, 1320.9998779296875],
                        [900.9999389648438, 1338.9998779296875],
                        [735.9999389648438, 1338.9998779296875],
                    ],
                },
                {
                    "cls_id": 16,
                    "label": "number",
                    "score": 0.8201410174369812,
                    "coordinate": [914, 1318, 949, 1341],
                    "order": 12,
                    "polygon_points": [
                        [914.0, 1318.0],
                        [948.0, 1318.0],
                        [948.0, 1340.0],
                        [914.0, 1340.0],
                    ],
                },
                {
                    "cls_id": 8,
                    "label": "footer",
                    "score": 0.8923327922821045,
                    "coordinate": [31, 1348, 868, 1371],
                    "order": None,
                    "polygon_points": [
                        [31.0, 1348.0],
                        [868.0, 1348.0],
                        [868.0, 1371.0],
                        [31.0, 1371.0],
                    ],
                },
            ],
        }
    )
    print(res[x.output_key])
