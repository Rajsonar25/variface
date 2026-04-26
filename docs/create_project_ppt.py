from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor

prs = Presentation()

# Theme-like constants
TITLE_COLOR = RGBColor(15, 43, 78)
ACCENT_COLOR = RGBColor(0, 120, 140)
TEXT_COLOR = RGBColor(40, 40, 40)


def add_title_slide(title, subtitle):
    slide = prs.slides.add_slide(prs.slide_layouts[0])
    slide.shapes.title.text = title
    slide.placeholders[1].text = subtitle

    title_tf = slide.shapes.title.text_frame
    title_run = title_tf.paragraphs[0].runs[0]
    title_run.font.size = Pt(42)
    title_run.font.bold = True
    title_run.font.color.rgb = TITLE_COLOR

    sub_tf = slide.placeholders[1].text_frame
    sub_run = sub_tf.paragraphs[0].runs[0]
    sub_run.font.size = Pt(20)
    sub_run.font.color.rgb = ACCENT_COLOR


def add_bullet_slide(title, bullets):
    slide = prs.slides.add_slide(prs.slide_layouts[1])
    slide.shapes.title.text = title

    title_tf = slide.shapes.title.text_frame
    title_run = title_tf.paragraphs[0].runs[0]
    title_run.font.color.rgb = TITLE_COLOR
    title_run.font.bold = True

    body = slide.placeholders[1].text_frame
    body.clear()

    for i, line in enumerate(bullets):
        p = body.add_paragraph() if i > 0 else body.paragraphs[0]
        p.text = line
        p.level = 0
        p.font.size = Pt(22)
        p.font.color.rgb = TEXT_COLOR


def add_two_column_slide(title, left_points, right_points, left_header, right_header):
    slide = prs.slides.add_slide(prs.slide_layouts[5])
    slide.shapes.title.text = title

    lbox = slide.shapes.add_textbox(Inches(0.7), Inches(1.5), Inches(5.8), Inches(5.2))
    rbox = slide.shapes.add_textbox(Inches(6.5), Inches(1.5), Inches(5.8), Inches(5.2))

    ltf = lbox.text_frame
    ltf.word_wrap = True
    ltf.text = left_header
    ltf.paragraphs[0].font.bold = True
    ltf.paragraphs[0].font.size = Pt(24)
    ltf.paragraphs[0].font.color.rgb = ACCENT_COLOR

    for point in left_points:
        p = ltf.add_paragraph()
        p.text = point
        p.level = 0
        p.font.size = Pt(20)
        p.font.color.rgb = TEXT_COLOR

    rtf = rbox.text_frame
    rtf.word_wrap = True
    rtf.text = right_header
    rtf.paragraphs[0].font.bold = True
    rtf.paragraphs[0].font.size = Pt(24)
    rtf.paragraphs[0].font.color.rgb = ACCENT_COLOR

    for point in right_points:
        p = rtf.add_paragraph()
        p.text = point
        p.level = 0
        p.font.size = Pt(20)
        p.font.color.rgb = TEXT_COLOR


add_title_slide(
    "Variface: Deepfake Detection System",
    "CNN + FastAPI + Next.js | Classroom Presentation"
)

add_bullet_slide("Problem Statement", [
    "Deepfakes threaten trust in media, identity, and security.",
    "Goal: classify media as REAL or DEEPFAKE with confidence.",
    "Need: fast, accurate, and explainable detection pipeline."
])

add_bullet_slide("Project Objective", [
    "Build end-to-end deepfake detection from dataset to UI.",
    "Use transfer learning to reduce training time and improve accuracy.",
    "Expose model through production-style API and modern frontend."
])

add_bullet_slide("Dataset Used", [
    "Source folder: archive/real_vs_fake/real-vs-fake",
    "Total images: 140,000 (balanced)",
    "Train: 100,000 (50k real + 50k fake)",
    "Validation: 20,000 (10k real + 10k fake)",
    "Test: 20,000 (10k real + 10k fake)"
])

add_bullet_slide("Preprocessing Pipeline", [
    "Resize all images to 224 x 224",
    "RGB conversion + normalization (ImageNet mean/std)",
    "Augmentations: rotation, brightness, contrast",
    "Generate metadata CSV for train/val/test",
    "Ensures consistent and reproducible training inputs"
])

add_bullet_slide("CNN and Model Architecture", [
    "Backbone: EfficientNet-B0 (ImageNet pre-trained)",
    "Transfer learning + fine-tuning for deepfake domain",
    "Custom head: 1280 -> 512 -> 256 -> 128 -> 2 logits",
    "BatchNorm + ReLU + Dropout to improve generalization",
    "Output classes: REAL (0), DEEPFAKE (1)"
])

add_bullet_slide("Training Strategy", [
    "Loss: BCEWithLogitsLoss",
    "Optimizer: Adam, learning rate 0.001, weight decay 1e-5",
    "Scheduler: CosineAnnealingLR",
    "Batch size: 32, Epochs: up to 50",
    "Early stopping patience: 5, gradient clipping enabled"
])

add_bullet_slide("Inference and Explainability", [
    "Input image -> preprocessing -> model forward pass",
    "Softmax probabilities used for confidence",
    "Prediction output: label + confidence + class probabilities",
    "Gradient-based saliency heatmap for interpretability",
    "Useful for debugging and trust in predictions"
])

add_two_column_slide(
    "System Architecture",
    [
        "Frontend: Next.js 16 + React 19 + TypeScript",
        "Pages: analyze, dashboard, history, auth",
        "Components: upload, results, timeline, URL scanner",
        "Supabase client for auth and data"
    ],
    [
        "Backend: FastAPI + Uvicorn",
        "Image/video/URL analysis endpoints",
        "Lazy ML loading and robust error handling",
        "Optional Supabase persistence"
    ],
    "Client Layer",
    "Server + ML Layer"
)

add_bullet_slide("Tech Stack", [
    "ML: PyTorch, torchvision, scikit-learn",
    "CV: OpenCV, MediaPipe, Pillow, imageio",
    "API: FastAPI, Pydantic, Uvicorn",
    "Frontend: Next.js, React, TypeScript, Tailwind",
    "Utilities: NumPy, pandas, matplotlib, supabase"
])

add_bullet_slide("Evaluation Metrics", [
    "Accuracy: total correctness",
    "Precision: quality of predicted deepfakes",
    "Recall: how many true deepfakes are detected",
    "F1-score: balance between precision and recall",
    "For security use-cases, high recall is especially important"
])

add_two_column_slide(
    "Strengths and Limitations",
    [
        "End-to-end production-style pipeline",
        "Balanced dataset reduces class bias",
        "Efficient model with practical inference speed",
        "Heatmap-based explainability"
    ],
    [
        "Domain shift on unseen generators",
        "Compression/noise can degrade performance",
        "Mostly face-centric approach",
        "Needs periodic retraining"
    ],
    "Strengths",
    "Limitations"
)

add_bullet_slide("Future Work", [
    "Temporal modeling for video (3D CNN/Transformer)",
    "Audio-visual consistency checks",
    "Ensembling and hard-negative mining",
    "Confidence calibration and drift monitoring",
    "Cloud deployment with MLOps automation"
])

add_bullet_slide("Conclusion", [
    "Variface demonstrates practical AI for deepfake detection.",
    "It combines CNN modeling + backend engineering + frontend UX.",
    "The system is accurate, explainable, and presentation-ready.",
    "Thank you."
])

output_path = "docs/Variface_Project_Presentation.pptx"
prs.save(output_path)
print(f"Saved: {output_path}")