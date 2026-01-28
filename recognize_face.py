import cv2
import sqlite3
import numpy as np
from face_engine import get_embedding, cosine_similarity

conn = sqlite3.connect("faces.db")
c = conn.cursor()

users = c.execute("SELECT id, name, face_embedding FROM users").fetchall()

cap = cv2.VideoCapture(0)

print("Press SPACE to scan face")

while True:
    ret, frame = cap.read()
    if not ret:
        continue

    cv2.imshow("Face Recognition", frame)

    key = cv2.waitKey(1)

    if key == 32:  # SPACE key
        emb = get_embedding(frame)

        if emb is None:
            print("No face detected")
            continue

        best_match = None
        best_score = 0

        for uid, name, blob in users:
            db_emb = np.frombuffer(blob, dtype=np.float32)
            score = cosine_similarity(emb, db_emb)

            if score > best_score:
                best_score = score
                best_match = name

        if best_score > 0.5:
            print("Recognized:", best_match, "Score:", best_score)
        else:
            print("Unknown face")

    if key == ord('q'):
        break

cap.release()
cv2.destroyAllWindows()
