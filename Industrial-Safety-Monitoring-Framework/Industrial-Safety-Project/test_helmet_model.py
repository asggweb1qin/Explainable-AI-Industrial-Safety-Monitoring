from ultralytics import YOLO
import cv2

model = YOLO("runs/detect/train-3/weights/best.pt")

camera = cv2.VideoCapture(0, cv2.CAP_DSHOW)

if not camera.isOpened():
    print("Camera cannot be opened")
    exit()

print("Helmet detection started. Press Q to stop.")

while True:
    ret, frame = camera.read()

    if not ret:
        print("Cannot read camera.")
        break

    results = model(frame, conf=0.25)

    annotated_frame = results[0].plot()

    cv2.imshow(
        "Industrial Safety - Helmet Detection",
        annotated_frame
    )

    if cv2.waitKey(1) & 0xFF == ord("q"):
        break

camera.release()
cv2.destroyAllWindows()