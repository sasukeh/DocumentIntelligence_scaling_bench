# Sample Documents

This directory is for placing sample documents for testing.

## Usage

1. Place a test PDF file as `sample.pdf`
2. Alternatively, load_test.py will automatically use an online sample document

## Online Sample

If no local file is present, the following Microsoft official sample is used:

- Layout sample: https://raw.githubusercontent.com/Azure-Samples/cognitive-services-REST-api-samples/master/curl/form-recognizer/sample-layout.pdf

## Notes

- When sending a large number of requests, small file sizes (under 1MB) are recommended
- Do not use documents containing confidential information such as actual contracts
- The online sample is a simple single-page PDF suitable for load testing
