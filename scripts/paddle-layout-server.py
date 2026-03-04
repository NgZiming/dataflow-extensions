import io
import asyncio
from fastapi import FastAPI, UploadFile, File
from PIL import Image
import numpy as np

from paddleocr import LayoutDetection  # Specialized layout-only class

app = FastAPI(title="PP-DocLayoutV3 Standalone API")

engine_lock = asyncio.Lock()

# Initialize layout detection only (no OCR recognition models loaded)
# model_name options: PP-DocLayout-S, PP-DocLayout-L, or PP-DocLayoutV3
layout_engine = LayoutDetection(
    model_name="PP-DocLayoutV3",
    model_dir="/data/share/models/PP-DocLayoutV3/",
    layout_nms=True,
    device="gpu",  # Use "cpu" if no GPU is available
)


@app.post("/detect-layout")
async def detect_layout(file: UploadFile = File(...)):
    # 1. Read and prepare image
    contents = await file.read()
    image = Image.open(io.BytesIO(contents)).convert("RGB")
    img_array = np.array(image)

    # 2. Run inference (Layout detection only)
    # Returns bounding boxes [xmin, ymin, xmax, ymax], labels, and confidence scores
    async with engine_lock:
        results = layout_engine.predict(img_array)

    # 3. Format output
    detected_elements = []
    for box in results[0].json["res"]["boxes"]:
        # PP-DocLayoutV3 results include: 'cls_id', 'label', 'score', 'coordinate'
        detected_elements.append(box)

    return {
        "filename": file.filename,
        "elements_count": len(detected_elements),
        "layout": detected_elements,
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
