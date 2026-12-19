@echo off
call .venv\Scripts\activate
python generate_demo_dataset.py
python train.py
python main.py
pause
