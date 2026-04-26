# Variface Deepfake Detection - Exam Speech Notes

## 1) 30-second project intro
- Project name: Variface Deepfake Image/Video Detection System.
- Goal: Detect whether a face media sample is REAL or DEEPFAKE using deep learning.
- Core idea: Transfer learning on EfficientNet-B0 + FastAPI backend + Next.js frontend.
- Why important: Deepfakes affect social trust, cyber security, elections, and identity verification.

## 2) Problem statement
- Binary classification task:
- Class 0 -> REAL
- Class 1 -> DEEPFAKE
- Input: Face image (and in API, video/url pipeline support exists).
- Output: Label + confidence score + optional visual explanation heatmap.

## 3) Dataset (most likely viva question)
- Dataset source in project: `archive/real_vs_fake/real-vs-fake`.
- Total samples: 140,000 face images.
- Class balance:
- REAL: 70,000
- FAKE: 70,000
- Split used in archive:
- Train: 100,000 (50k real + 50k fake)
- Validation: 20,000 (10k real + 10k fake)
- Test: 20,000 (10k real + 10k fake)
- Benefit: Balanced classes reduce bias toward one class.

## 4) Data preprocessing pipeline
- Resize all images to 224 x 224.
- RGB conversion and normalization (ImageNet mean/std).
- Controlled augmentations for robustness:
- rotation (+/-15 deg)
- brightness shift
- contrast shift
- Metadata CSV generation for train/val/test pipelines.

## 5) CNN + transfer learning explanation
- Backbone: EfficientNet-B0 pre-trained on ImageNet.
- Why EfficientNet-B0:
- Good accuracy-to-parameter ratio.
- Lightweight (~4.15M params), deployable on modest hardware.
- Transfer learning meaning:
- Reuse low-level visual features learned from large dataset.
- Fine-tune on deepfake-specific patterns.

## 6) Model architecture details
- Input tensor: (3, 224, 224).
- Feature extractor: EfficientNet-B0 backbone.
- Custom classification head:
- Linear 1280 -> 512 -> BatchNorm -> ReLU -> Dropout
- Linear 512 -> 256 -> BatchNorm -> ReLU -> Dropout
- Linear 256 -> 128 -> BatchNorm -> ReLU -> Dropout
- Linear 128 -> 2 logits
- Prediction: Softmax over 2 classes.

## 7) Training strategy
- Loss: BCEWithLogitsLoss applied on deepfake logit.
- Optimizer: Adam (lr 0.001, weight decay 1e-5).
- Scheduler: CosineAnnealingLR.
- Batch size: 32.
- Epochs: up to 50.
- Early stopping patience: 5.
- Gradient clipping (max norm 1.0) for stable training.

## 8) Inference pipeline (how prediction works)
- Load image -> preprocess -> tensor -> model forward pass.
- Compute probabilities with softmax.
- Choose max-probability class.
- Return:
- label (REAL/DEEPFAKE)
- confidence
- per-class probabilities
- timestamp/metadata
- Optional heatmap:
- Computes gradient-based saliency for interpretability.

## 9) Backend architecture
- Framework: FastAPI.
- Features:
- Lazy model loading on startup.
- REST endpoints for image, batch, video, URL analysis.
- CORS enabled for frontend integration.
- Optional Supabase persistence for user/prediction history.
- Health endpoint for monitoring/deployment checks.

## 10) Frontend architecture
- Framework: Next.js 16 + React 19 + TypeScript.
- UI modules include upload panel, result panel, frame timeline, URL scanner, dashboard/history.
- Uses Supabase client for auth/data flows.
- Designed for interactive analysis and user-level prediction tracking.

## 11) Tech stack summary
- Deep learning: PyTorch, torchvision.
- CV and media: OpenCV, MediaPipe, Pillow, imageio, librosa, yt-dlp.
- API: FastAPI, Uvicorn, Pydantic.
- Data and ML utils: NumPy, pandas, scikit-learn, scipy.
- Frontend: Next.js, React, TypeScript, Tailwind.
- Cloud/data: Supabase (optional persistence/auth).

## 12) Metrics to explain in exam
- Accuracy = overall correct predictions / total samples.
- Precision (deepfake) = out of predicted deepfakes, how many are truly fake.
- Recall (deepfake) = out of all true deepfakes, how many model catches.
- F1-score = harmonic mean of precision and recall.
- Why recall matters here: missing a deepfake can be risky in real-world security use cases.

## 13) Strengths of project
- End-to-end pipeline (data -> training -> API -> UI).
- Real deployment-style structure, not just notebook code.
- Explainability support via heatmap.
- Balanced dataset and proper train/val/test separation.

## 14) Limitations (important to mention honestly)
- Mostly face-image based; may struggle on unseen manipulation styles.
- Compression/noise/adversarial artifacts can reduce performance.
- Domain shift risk (different cameras, lighting, ethnic distributions).
- Real-time video accuracy depends on frame sampling and compute budget.

## 15) Future improvements
- Temporal models for video (3D CNN/Transformer over frame sequence).
- Add audio-visual consistency checks.
- Use model ensembling and hard-negative mining.
- Deploy with drift monitoring and periodic retraining.
- Calibrate confidence scores for better decision thresholds.

## 16) Ready-to-speak flow (2-3 minute script skeleton)
- Start with problem impact.
- Explain dataset and why balanced classes matter.
- Explain CNN transfer learning and EfficientNet choice.
- Walk through training setup and evaluation metrics.
- Show system architecture (frontend + API + model).
- End with strengths, limitations, and future work.

## 17) 20 probable viva questions with crisp answers
1. Why CNN for deepfake detection?
- CNN learns spatial texture artifacts and facial inconsistencies that handcrafted features miss.
2. Why transfer learning?
- It reduces training time/data need and improves generalization.
3. Why EfficientNet-B0, not heavier models?
- Better speed-memory tradeoff with strong accuracy.
4. Why 224x224 input?
- Standard EfficientNet resolution with manageable compute.
5. Why BCEWithLogitsLoss?
- Numerically stable for binary classification logits.
6. Why class-balanced dataset?
- Prevents majority-class bias and misleading accuracy.
7. Why use validation split separately?
- For tuning and early stopping without touching final test set.
8. Why early stopping?
- Stops overfitting when validation loss no longer improves.
9. Why cosine scheduler?
- Smooth LR decay often improves convergence.
10. Why gradient clipping?
- Stabilizes updates and prevents exploding gradients.
11. Difference between precision and recall?
- Precision: prediction purity; recall: coverage of true positives.
12. Which is more critical here?
- Recall for deepfake class is often critical to avoid misses.
13. Why heatmap/explainability?
- Builds trust and helps debug model focus.
14. Can model fail on new generators?
- Yes, unseen generation methods can cause domain shift.
15. How do you reduce false positives?
- Threshold tuning, calibration, and better hard-negative training.
16. How to improve robustness?
- Diverse data, compression augmentations, and ensemble methods.
17. Why FastAPI backend?
- Async, high-performance, typed schemas, automatic docs.
18. Why Next.js frontend?
- Component architecture, routing, strong TypeScript support.
19. How to deploy this project?
- Containerize backend/frontend, expose APIs, add monitoring.
20. Real-world ethical concerns?
- Privacy, misuse, bias, and over-reliance without human review.

## 18) One-line closing for speech
- "This project combines deep learning, software engineering, and responsible AI principles to build a practical deepfake detection system that is accurate, explainable, and deployment-ready."