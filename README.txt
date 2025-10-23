SmartHealth Avatar App
----------------------

1) Put Training.csv into `data/` folder (numeric features + label column named prognosis/target/...).
2) Create venv and install dependencies:
   python -m venv .venv
   .\.venv\Scripts\activate
   pip install -r requirements.txt

3) Initialize DB (optional - app will auto-init on first run):
   python db_init.py

4) Train model:
   python train_model.py

5) Run Streamlit app:
   streamlit run app.py

Default admin: admin@smarthealth.local / admin123
