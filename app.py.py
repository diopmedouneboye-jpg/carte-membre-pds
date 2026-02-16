import streamlit as st
import qrcode
from PIL import Image
import pandas as pd
import io
from datetime import datetime
from streamlit_gsheets import GSheetsConnection
from fpdf import FPDF
import requests

# --- CONFIGURATION DE LA PAGE ---
st.set_page_config(page_title="Portail Membres PDS", page_icon="🔵", layout="wide")

# URL du logo officiel (Épi de mil)
LOGO_URL = "https://upload.wikimedia.org/wikipedia/commons/thumb/a/a2/Logo_PDS_Senegal.png/200px-Logo_PDS_Senegal.png"

# --- URL DE VOTRE GOOGLE SHEETS (À REMPLACER PAR LE VÔTRE) ---
URL_SHEET = https://docs.google.com/spreadsheets/d/1tepCXPsDqdxsDK-9gpw8CmPYGLHXaPJGnGRmRxWRNzY/edit?gid=0#gid=0

# --- DESIGN PERSONNALISÉ (Style PDS) ---
st.markdown("""
    <style>
    .stApp { background-color: #F0F4F8; }
    .stButton>button {
        border-radius: 50px;
        background-color: #003399; /* Bleu PDS */
        color: white;
        font-weight: bold;
        border: 2px solid #FFCC00; /* Jaune PDS */
        padding: 10px 25px;
    }
    .stButton>button:hover { background-color: #FFCC00; color: #003399; }
    [data-testid="stSidebar"] { background-color: #003399; color: white; }
    [data-testid="stSidebar"] * { color: white !important; }
    h1, h2 { color: #003399 !important; }
    </style>
    """, unsafe_allow_html=True)

# --- SÉCURITÉ ---
if "auth" not in st.session_state: st.session_state["auth"] = False
if not st.session_state["auth"]:
    st.title("🔐 Accès Restreint - PDS")
    code = st.text_input("Code d'accès confidentiel", type="password")
    if st.button("Se connecter"):
        if code == "PDS2026":
            st.session_state["auth"] = True
            st.rerun()
    st.stop()

# --- CONNEXION DONNÉES ---
conn = st.connection("gsheets", type=GSheetsConnection)

def generer_id(df):
    annee = datetime.now().year
    num = len(df) + 1
    return f"PDS-{annee}-{num:04d}"

def generer_qr(data, logo_url):
    qr = qrcode.QRCode(version=1, error_correction=qrcode.constants.ERROR_CORRECT_H, box_size=10, border=4)
    qr.add_data(data)
    qr.make(fit=True)
    img_qr = qr.make_image(fill_color="#003399", back_color="white").convert('RGB')
    try:
        logo = Image.open(requests.get(logo_url, stream=True).raw).resize((img_qr.size[0]//4, img_qr.size[1]//4))
        pos = ((img_qr.size[0]-logo.size[0])//2, (img_qr.size[1]-logo.size[1])//2)
        img_qr.paste(logo, pos)
    except: pass
    return img_qr

# --- MENU ---
with st.sidebar:
    st.image(LOGO_URL, width=120)
    st.write("### GESTION DES MILITANTS")
    menu = st.radio("Navigation", ["Tableau de Bord", "Nouvelle Inscription", "Rechercher / Gérer"])

# --- 1. TABLEAU DE BORD ---
if menu == "Tableau de Bord":
    st.title("📊 État des effectifs")
    df = conn.read(spreadsheet=URL_SHEET)
    if not df.empty:
        col1, col2 = st.columns(2)
        col1.metric("Total Militants", len(df))
        col2.metric("Sections actives", df['Section'].nunique())
        
        st.subheader("📍 Répartition par Section")
        st.bar_chart(df['Section'].value_counts())
        
        if st.button("📄 Exporter la liste en PDF"):
            pdf = FPDF()
            pdf.add_page()
            pdf.set_font("Arial", 'B', 16)
            pdf.cell(190, 10, "PDS - REGISTRE DES MEMBRES", ln=True, align='C')
            pdf.set_font("Arial", '', 10)
            for i, r in df.iterrows():
                pdf.cell(190, 8, f"{r['ID_Membre']} - {r['Prénom']} {r['Nom']} ({r['Section']})", ln=True)
            st.download_button("📥 Télécharger le PDF", pdf.output(dest='S').encode('latin-1'), "Rapport_PDS.pdf")
    else:
        st.info("Aucune donnée disponible.")

# --- 2. INSCRIPTION ---
elif menu == "Nouvelle Inscription":
    st.title("➕ Inscrire un Militant")
    df_actuel = conn.read(spreadsheet=URL_SHEET)
    with st.form("inscription"):
        p, n = st.text_input("Prénom"), st.text_input("Nom")
        prof = st.text_input("Profession")
        sect = st.selectbox("Section", ["Dakar", "Touba", "Thiès", "Saint-Louis", "Ziguinchor", "Autre"])
        if st.form_submit_button("Valider l'adhésion"):
            nouveau_id = generer_id(df_actuel)
            nouvelle_ligne = pd.DataFrame([{"ID_Membre": nouveau_id, "Prénom": p, "Nom": n, "Profession": prof, "Section": sect, "Date": datetime.now().strftime("%d/%m/%Y")}])
            conn.update(spreadsheet=URL_SHEET, data=pd.concat([df_actuel, nouvelle_ligne]))
            st.success(f"Inscrit avec l'ID : {nouveau_id}")
            st.image(generer_qr(f"PDS ID:{nouveau_id}\n{p} {n}", LOGO_URL), width=200)

# --- 3. RECHERCHE ---
elif menu == "Rechercher / Gérer":
    st.title("🔍 Rechercher un Membre")
    nom_q = st.text_input("Nom du membre").upper()
    if nom_q:
        df = conn.read(spreadsheet=URL_SHEET)
        res = df[df['Nom'].str.upper() == nom_q]
        for i, r in res.iterrows():
            with st.expander(f"{r['Prénom']} {r['Nom']} ({r['ID_Membre']})"):
                st.write(f"Section : {r['Section']}")
                if st.button(f"🗑️ Supprimer {r['ID_Membre']}", key=str(i)):
                    conn.update(spreadsheet=URL_SHEET, data=df.drop(i))
                    st.rerun()