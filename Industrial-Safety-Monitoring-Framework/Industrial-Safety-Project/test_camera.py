import cv2

camera = cv2.VideoCapture(0, cv2.CAP_DSHOW)

if not camera.isOpened():
    print("Camera cannot be opened")
    exit()

print("Camera is working. Press Q to close.")

while True:
    ret, frame = camera.read()

    if not ret:
        print("Cannot read camera frame")
        break

    cv2.imshow("Industrial Safety Camera Test", frame)

    if cv2.waitKey(1) & 0xFF == ord("q"):
        break

camera.release()
cv2.destroyAllWindows()