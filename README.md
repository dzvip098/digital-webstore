# Digital Product Webstore with KHQR Payment

This is a Python Flask-based webstore for selling digital products with KHQR (Cambodia QR) payment integration.

## Features
- Product listing
- Shopping cart
- Checkout with KHQR payment
- Automated digital delivery

## Setup Instructions
1. Install Python 3.8+
2. Create a virtual environment:
   ```powershell
   python -m venv venv
   .\venv\Scripts\activate
   ```
3. Install dependencies:
   ```powershell
   pip install flask qrcode pillow
   ```
4. Run the app:
   ```powershell
   python app.py
   ```

## Notes
- Replace placeholder products and delivery logic with your actual digital products.
- KHQR payment is implemented via QR code generation; you must verify payment manually or integrate with a payment gateway for automation.
