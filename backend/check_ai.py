import argparse
import json
import platform

import cv2

from app.services.alpr import alpr_service


def probe_camera(device_index: int) -> dict:
    backend = cv2.CAP_DSHOW if platform.system() == "Windows" else cv2.CAP_ANY
    capture = cv2.VideoCapture(device_index, backend)
    try:
        if not capture.isOpened():
            return {
                "status": "CAMERA_UNAVAILABLE",
                "device_index": device_index,
                "error": "The camera could not be opened; it may be unavailable or busy.",
            }
        ok, frame = capture.read()
        if not ok or frame is None:
            return {
                "status": "CAMERA_UNAVAILABLE",
                "device_index": device_index,
                "error": "The camera opened but did not return a frame.",
            }
        height, width = frame.shape[:2]
        return {
            "status": "CAMERA_AVAILABLE",
            "device_index": device_index,
            "frame_width": width,
            "frame_height": height,
        }
    except Exception as exc:
        return {
            "status": "CAMERA_UNAVAILABLE",
            "device_index": device_index,
            "error": f"{type(exc).__name__}: {str(exc)[:240]}",
        }
    finally:
        capture.release()


def main() -> None:
    parser = argparse.ArgumentParser(description="Report verified AI and camera readiness.")
    parser.add_argument(
        "--initialize-ocr",
        action="store_true",
        help="Initialize the configured EasyOCR reader; this may download language weights.",
    )
    parser.add_argument(
        "--probe-camera",
        type=int,
        metavar="INDEX",
        help="Open the specified local camera once and release it after reading one frame.",
    )
    args = parser.parse_args()

    if args.initialize_ocr:
        alpr_service.initialize_ocr()
    report = alpr_service.status()
    report["camera"] = (
        probe_camera(args.probe_camera)
        if args.probe_camera is not None
        else {"status": "REAL_FOOTAGE_NOT_TESTED"}
    )
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
