# Real-Time Signature Verification System — தமிழ் Guide

## இந்த version என்ன செய்கிறது?

இது ஒரு **real-time college project**. Signature-ஐ இரண்டு வழிகளில் கொடுக்கலாம்:

1. **Import Signature Image** — JPG/PNG போன்ற image file.
2. **Take from Camera** — webcam-ல் signature வைத்து Capture செய்யலாம்.

Scan செய்யும் போது system database-ல் இருக்கும் **அனைத்து registered signatures**-ஐ compare செய்கிறது.

- Match கிடைத்தால் → matched person + similarity percentage காட்டும்.
- Match கிடைக்கவில்லை என்றால் → **"Signature not registered. Register this signature now?"** என்று கேட்கும்.
- Yes கொடுத்தால் அந்த scanned image-ஐ புதிய reference signature-ஆக register செய்யலாம்.
- ஒரே person-க்கு 2–3 genuine reference signatures வைத்தால் matching stability மேம்படும்.

## முக்கியமான technical idea

இந்த runnable version **CNN model இல்லாமலேயே immediate verification** செய்யும் வகையில் reference-based computer-vision verification engine பயன்படுத்துகிறது. Signature-ன் normalized shape, pixel correlation, overlap (IoU), distance/shape similarity மற்றும் row/column stroke distribution ஆகியவற்றை combine செய்து 0–100% similarity score உருவாக்குகிறது.

Report-ல் CNN classification குறிப்பிடப்பட்டுள்ளது. Academic consistency-க்காக CNN training/ML chapter வைத்துக்கொள்ளலாம்; ஆனால் **real-time scan/register workflow உடனடியாக இயங்க வேண்டும் என்பதால் verification screen-ன் default path இந்த reference-based engine**.

## Windows-ல் எப்படி Run செய்வது?

### 1. Python install

Python 3.10 அல்லது 3.11 install செய்யலாம்.

Install செய்யும்போது **Add Python to PATH** tick செய்யவும்.

### 2. Project extract

ZIP-ஐ extract செய்து `signature_verification_project` folder-ஐ VS Code-ல் open செய்யவும்.

### 3. Virtual environment

VS Code Terminal-ல்:

```powershell
python -m venv .venv
.venv\Scripts\activate
```

### 4. Libraries

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 5. Application start

```powershell
python app.py
```

### 6. First real test

முதலில் `Register New Signature` press செய்யவும்.

- Person name / ID கொடுக்கவும்.
- அவருடைய genuine signature image-ஐ import செய்யவும்.
- குறைந்தது 2–3 genuine images add செய்வது நல்லது.
- `REGISTER` press செய்யவும்.

அடுத்து `Back` → `Import Signature Image` → வேறு sample signature → `SCAN & ANALYSE`.

### 7. Camera test

`Take from Camera` press செய்யவும்.

Camera window open ஆகும்.

Signature paper-ஐ camera முன் வைத்து `Capture` press செய்யவும்.

அந்த captured image scan screen-க்கு வரும். பின்னர் `SCAN & ANALYSE` press செய்யவும்.

### 8. No match case

Registered signatures-க்கு பொருந்தாத signature-ஐ scan செய்தால்:

```text
NO MATCH FOUND
Best similarity: xx.xx%
```

அதன் பிறகு:

```text
No registered signature matched this scan.
Would you like to register this signature now?
```

என்று கேட்கும்.

`Yes` → name/ID → register.

## Project folders

```text
signature_verification_project/
│
├── app.py                 # Main GUI + image import + webcam
├── verifier.py            # Real-time signature matching engine
├── preprocessing.py       # Signature normalization
├── database.py            # SQLite user/reference database
├── generate_demo_dataset.py
├── requirements.txt
│
├── data/
│   ├── captures/          # Camera captures
│   ├── signatures/        # Registered reference signatures
│   └── signatures.db      # SQLite database (created automatically)
│
└── tests/
    └── test_verifier.py
```

## Test the code

```powershell
pytest -q
```

## Demo images (optional)

Demo images are only for testing the UI flow. They are synthetic and **not real signatures**, so do not use them to claim accuracy.

```powershell
python generate_demo_dataset.py
```

## Viva-க்கு சொல்ல வேண்டிய flow

```text
Image Import / Camera
        ↓
Image Preprocessing
        ↓
Signature Normalization
        ↓
Feature / Shape Similarity
        ↓
Compare with Registered Reference Database
        ↓
Best Match + Similarity Score
        ↓
 ┌───────────────────────────┐
 │ Match threshold passed?   │
 └─────────────┬─────────────┘
          YES  │  NO
           ↓       ↓
     Matched Person   Ask Registration
```

## Important limitation

ஒரு signature image மட்டும் வைத்து உலகத்தில் எந்த மனிதர் என்று system தெரிந்துகொள்ள முடியாது. System database-ல் **முன்பே registered செய்யப்பட்ட reference signatures** இருக்க வேண்டும்.

மேலும் camera quality, scan angle, pen variation, crop, lighting, paper background, signature variation போன்றவை score-ஐ பாதிக்கலாம். Threshold-ஐ genuine மற்றும் forged validation samples கொண்டு tune செய்ய வேண்டும்.

இது college/educational project; legal identity authentication device அல்ல.

## Registered Users — Edit / Add / Replace / Delete

`Registered Users` button மூலம் existing users-ஐ manage செய்யலாம்.

### User details edit

ஒரு user select செய்து `Edit / Manage Signatures` press செய்யவும்.

- Person name / ID மாற்றலாம்.
- New password கொடுத்து update செய்யலாம்.
- Save User Changes மூலம் save செய்யலாம்.

### Additional signature add

அதே user-க்கு புதிய genuine signature sample add செய்யலாம்:

- `Add Signature` → image import
- `Camera Add` → webcam capture

ஒரே person-க்கு பல genuine reference signatures வைத்திருக்கலாம்.

### Existing signature modify / replace

Registered signature-ஐ select செய்து:

- `Replace with Image` → புதிய image வைத்து replace
- `Camera Replace` → webcam மூலம் புதிய signature capture செய்து replace

### Individual signature delete

`Delete Selected` மூலம் selected reference மட்டும் delete செய்யலாம்.

System ஒரு user-க்கு குறைந்தது **ஒரு reference signature** இருக்குமாறு பாதுகாக்கிறது. கடைசி reference-ஐ delete செய்ய வேண்டுமெனில் அந்த user-ஐ முழுவதுமாக Delete User செய்யலாம்.

### Whole user delete

`Registered Users` screen-ல் user select → `Delete User`.

இதனால் அந்த user மற்றும் அவருடைய registered reference signature records அனைத்தும் delete செய்யப்படும். Delete operation confirmation கேட்கும்.

## Updated management flow

```text
REGISTERED USERS
       ↓
Select Person
       ↓
EDIT / MANAGE SIGNATURES
       ├── Edit Name / ID
       ├── Change Password
       ├── Add Signature (Image)
       ├── Add Signature (Camera)
       ├── Replace Signature (Image)
       ├── Replace Signature (Camera)
       └── Delete Signature

DELETE USER
       ↓
Delete Person + All References
```
