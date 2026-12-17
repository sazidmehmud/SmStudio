# 🚀 SmStudio — Termux Setup (৩ ধাপ)

## ধাপ ১: স্ক্রিপ্ট ইনস্টল (সিস্টেম প্যাকেজ + পাইথন প্যাকেজ অটো)
    cd ~/SmStudio
    bash scripts/setup_termux.sh

## ধাপ ২: Requirements (স্ক্রিপ্টে হয়ে গেলেও আলাদাভাবে চাইলে)
    pip install -r requirements.txt

## ধাপ ৩: অ্যাপ চালান
    python main.py

---
### ⚠️ মনে রাখবেন
- ভুল: `pip install requirements.txt` ❌
- সঠিক: `pip install -r requirements.txt` ✅
- Termux Clear Data করলে বা নতুন ফোনে শুধু ধাপ ১ → ২ → ৩ আবার করুন।
