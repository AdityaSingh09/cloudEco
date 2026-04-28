import base64
import uuid

from locust import HttpUser, task, constant_pacing


class WasteUser(HttpUser):
    # Each user offers up to 1 RPS. With -u 30 that's an offered load of
    # ~30 RPS, well above the server's expected ceiling, so the test will
    # find the true sustained QPS.
    wait_time = constant_pacing(0)

    def on_start(self):
        with open("tests/image_phone.jpeg", "rb") as f:
            self.image_data = base64.b64encode(f.read()).decode()

    @task
    def predict(self):
        self.client.post(
            "/api/predict",
            json={
                "uuid": str(uuid.uuid4()),
                "image": self.image_data,
            },
        )
