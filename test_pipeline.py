"""Quick test of the prediction pipeline — direct inference + API test."""
import sys, os, glob

# ── Part 1: Direct inference test (no server needed) ──
script_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(script_dir, "src"))
os.chdir(os.path.join(script_dir, "src"))

from inference import DeepfakePredictor

print("=" * 60)
print("  DIRECT INFERENCE TEST (new model)")
print("=" * 60)

predictor = DeepfakePredictor()

real_imgs = sorted(glob.glob(os.path.join(script_dir, "archive/real_vs_fake/real-vs-fake/test/real/*.jpg")))[:3]
fake_imgs = sorted(glob.glob(os.path.join(script_dir, "archive/real_vs_fake/real-vs-fake/test/fake/*.jpg")))[:3]

correct = 0
total = 0

print("\n--- Real images ---")
for img in real_imgs:
    r = predictor.predict(img, return_probabilities=True)
    ok = r["label"] == "REAL"
    correct += ok
    total += 1
    print(f"  {os.path.basename(img):30s} -> {r['label']:8s} ({r['confidence']:.2%}) {'OK' if ok else 'WRONG'}")

print("\n--- Fake images ---")
for img in fake_imgs:
    r = predictor.predict(img, return_probabilities=True)
    ok = r["label"] == "DEEPFAKE"
    correct += ok
    total += 1
    print(f"  {os.path.basename(img):30s} -> {r['label']:8s} ({r['confidence']:.2%}) {'OK' if ok else 'WRONG'}")

print(f"\nDirect test: {correct}/{total} correct")

# ── Part 2: API test (requires server running on port 8000) ──
import urllib.request, json

print("\n" + "=" * 60)
print("  API ENDPOINT TEST")
print("=" * 60)

try:
    health = json.loads(urllib.request.urlopen("http://localhost:8000/health").read())
    print(f"\nHealth: {health}")
except Exception as e:
    print(f"\nServer not running (http://localhost:8000) — skipping API test: {e}")
    sys.exit(0)

boundary = "----FormBoundary123"
os.chdir(script_dir)

for label, img_path in [("REAL", real_imgs[0]), ("FAKE", fake_imgs[0])]:
    with open(img_path, "rb") as f:
        img_data = f.read()

    body = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="file"; filename="{os.path.basename(img_path)}"\r\n'
        f"Content-Type: image/jpeg\r\n\r\n"
    ).encode() + img_data + f"\r\n--{boundary}--\r\n".encode()

    req = urllib.request.Request(
        "http://localhost:8000/api/predict",
        data=body,
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
    )

    try:
        resp = urllib.request.urlopen(req)
        result = json.loads(resp.read().decode())
        print(f"\n{label} image ({os.path.basename(img_path)}):")
        for k, v in result.items():
            if k not in ("heatmap",):
                print(f"  {k}: {v}")
    except Exception as e:
        print(f"{label} image -> ERROR: {e}")

print("\nAll tests done.")
