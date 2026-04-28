import base64
import json
import uuid
from pathlib import Path

import requests


API_URL_PREDICT = "http://34.68.122.61:30080/api/predict"
API_URL_ANNOTATE = "http://34.68.122.61:30080/api/annotate"

# Change this if your sample image has a different name
IMAGE_PATH = Path("tests") / "image_phone.jpeg"


def image_to_base64(image_path: Path) -> str:
    with open(image_path, "rb") as f:
        return base64.b64encode(f.read()).decode("utf-8")


def save_base64_image(base64_string: str, output_path: Path) -> None:
    image_bytes = base64.b64decode(base64_string)
    with open(output_path, "wb") as f:
        f.write(image_bytes)


def main():
    if not IMAGE_PATH.exists():
        print(f"Image not found: {IMAGE_PATH}")
        return

    payload = {
        "uuid": str(uuid.uuid4()),
        "image": image_to_base64(IMAGE_PATH)
    }

    print("Sending request to /api/predict ...")
    response = requests.post(API_URL_PREDICT, json=payload, timeout=120)
    print("Status:", response.status_code)

    if response.status_code != 200:
        print(response.text)
        return

    predict_result = response.json()
    print(json.dumps(predict_result, indent=2))

    print("\nSending request to /api/annotate ...")
    response2 = requests.post(API_URL_ANNOTATE, json=payload, timeout=120)
    print("Status:", response2.status_code)

    if response2.status_code != 200:
        print(response2.text)
        return

    annotate_result = response2.json()
    output_path = Path("tests") / "annotated_output.jpg"
    save_base64_image(annotate_result["annotated_image"], output_path)
    print(f"Annotated image saved to: {output_path}")


if __name__ == "__main__":
    main()