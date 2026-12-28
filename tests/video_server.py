import asyncio

import cv2
import websockets


async def main():
    uri = "ws://127.0.0.1:8000/api/v1/detection/video"

    cap = cv2.VideoCapture(0)

    async with websockets.connect(uri) as websocket:
        while cap.isOpened():
            success, frame = cap.read()

            if not success:
                break

            # Encode frame as JPEG
            _, buffer = cv2.imencode(".jpg", frame)

            # Send JPEG bytes
            await websocket.send(buffer.tobytes())

            # Receive processed frame
            processed_bytes = await websocket.recv()

            # Decode received frame
            import numpy as np

            processed = cv2.imdecode(
                np.frombuffer(processed_bytes, np.uint8),
                cv2.IMREAD_COLOR,
            )

            cv2.imshow("Object Detection", processed)

            if cv2.waitKey(1) & 0xFF == ord("q"):
                break

    cap.release()
    cv2.destroyAllWindows()


asyncio.run(main())
