from deepface import DeepFace
import numpy as np

def get_embedding(frame):
    try:
        result = DeepFace.represent(frame, model_name='Facenet', enforce_detection=False)
        if isinstance(result, list) and len(result) > 0:
            return np.array(result[0]['embedding'], dtype=np.float32)
        return None
    except:
        return None

def cosine_similarity(a, b):
    return np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b))
