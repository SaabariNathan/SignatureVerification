# Signature Verification System Using Python

## Project Overview
This project is a Python-based Signature Verification System that identifies and verifies handwritten signatures by comparing an uploaded signature image against previously stored signature records in a local database.

Users can upload a signature image, and the system automatically compares it with existing database records to identify the person and calculate the signature matching percentage.

## Key Features

- **Upload Signature:** Allows users to upload a handwritten signature image for verification.
- **Signature Recognition:** Compares the uploaded signature against signatures stored in the local database.
- **Database Integration:** Stores registered signatures along with the corresponding person's details.
- **Matching Percentage:** Calculates and displays the similarity percentage between the uploaded signature and stored signatures.
- **Person Identification:** If a matching signature is found, displays the corresponding person's name and matching percentage.
- **Unknown Signature Detection:** If no suitable match is found, displays "No Person Found".
- **Automated Verification:** Automatically processes the uploaded signature and provides the verification result.

## How It Works

1. Open the Signature Verification System.
2. Upload a signature image using the upload option.
3. The system processes the uploaded signature.
4. Compares the uploaded signature with all registered signatures in the local database.
5. Calculates the matching percentage.
6. If a matching signature is found, displays the person's name and matching percentage.
7. If no matching signature is found, displays "No Person Found".

## Expected Output

**Case 1: Signature Matched**
- Person Name: Registered Person's Name
- Matching Percentage: 95%
- Result: Signature Matched Successfully

**Case 2: Signature Not Matched**
- Person Name: No Person Found
- Result: Signature Not Matched

## Project Objective
The main objective of this project is to develop an automated signature verification system that allows users to upload handwritten signature images, compare them with locally stored database records, identify registered individuals, and detect unknown signatures based on signature similarity.
