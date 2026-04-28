import base64
import cv2
import numpy as np


def decode_base64_image(base64_string: str) -> np.ndarray:
    """
    Decode a base64 string into an OpenCV BGR image.
    """
    try:
        image_bytes = base64.b64decode(base64_string)
        image_array = np.frombuffer(image_bytes, dtype=np.uint8)
        image = cv2.imdecode(image_array, cv2.IMREAD_COLOR)

        if image is None:
            raise ValueError("Decoded image is empty or invalid.")

        return image
    except Exception as e:
        raise ValueError(f"Failed to decode base64 image: {str(e)}")


def encode_image_to_base64(image: np.ndarray) -> str:
    """
    Encode an OpenCV BGR image into base64 string.
    """
    success, buffer = cv2.imencode(".jpg", image)
    if not success:
        raise ValueError("Failed to encode image.")

    return base64.b64encode(buffer.tobytes()).decode("utf-8")