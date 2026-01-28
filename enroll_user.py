import cv2
from deepface import DeepFace
import numpy as np
import sqlite3

name = input("Enter user name: ")

cap = cv2.VideoCapture(0)

print("Press Q to capture face")

while True:
    ret, frame = cap.read()
    if not ret:
        continue

    try:
        result = DeepFace.represent(frame, model_name='Facenet', enforce_detection=False)
        if isinstance(result, list) and len(result) > 0:
            emb = np.array(result[0]['embedding'], dtype=np.float32)

            conn = sqlite3.connect("faces.db")
            c = conn.cursor()
            c.execute("INSERT INTO users (name, face_embedding) VALUES (?, ?)",
                      (name, emb.tobytes()))
            conn.commit()
            conn.close()

            print("User registered:", name)
            break
    except Exception as e:
        print(f"Error: {e}")

    cv2.imshow("Enroll Face", frame)

    if cv2.waitKey(1) & 0xFF == ord('q'):
        print("Canceled")
        break

cap.release()
cv2.destroyAllWindows()
