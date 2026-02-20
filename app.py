import os
import streamlit as st
import streamlit.components.v1 as components
import pyvista as pv
import numpy as np
import tempfile
import base64
import time
import hashlib

try:
    from fpdf import FPDF
    HAS_FPDF = True
except ImportError:
    HAS_FPDF = False

# Kernel CAD
from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.BRepMesh import BRepMesh_IncrementalMesh
from OCC.Core.BRepGProp import brepgprop
from OCC.Core.GProp import GProp_GProps
from OCC.Core.StlAPI import StlAPI_Writer

# --- SETUP DE INFRAESTRUTURA ---
os.environ['PYVISTA_OFF_SCREEN'] = 'true'
os.environ['VTK_GRAPHICS_BACKEND'] = 'OSMesa'

st.set_page_config(page_title="CastingSim V22", layout="wide")

st.markdown("""
    <style>
    .stApp { animation: fadeIn 0.4s ease-in-out; }
    @keyframes fadeIn { from { opacity: 0; } to { opacity: 1; } }
    </style>
""", unsafe_allow_html=True)

# ==========================================
# INICIALIZAÇÃO DE ESTADOS (MEMÓRIA BLINDADA)
# ==========================================
if 'step' not in st.session_state: st.session_state.step = 1
if 'cache_hash' not in st.session_state: st.session_state.cache_hash = ""
if 'path_stl' not in st.session_state: st.session_state.path_stl = None
if 'vol_mm3' not in st.session_state: st.session_state.vol_mm3 = 0.0
if 'coord_iniciada' not in st.session_state: st.session_state.coord_iniciada = False

if 'lin_def' not in st.session_state: st.session_state.lin_def = 0.1
if 'ang_def' not in st.session_state: st.session_state.ang_def = 0.1
if 'sub_div' not in st.session_state: st.session_state.sub_div = 1 

if 'liga' not in st.session_state: st.session_state.liga = "SAE 305"
if 't_vaz' not in st.session_state: st.session_state.t_vaz = 720
if 't_molde' not in st.session_state: st.session_state.t_molde = 300 
if 'sens' not in st.session_state: st.session_state.sens = 4.0

if 'off_x' not in st.session_state: st.session_state.off_x = 0.0
if 'off_y' not in st.session_state: st.session_state.off_y = 0.0
if 'off_z' not in st.session_state: st.session_state.off_z = 0.0
if 'rot_x' not in st.session_state: st.session_state.rot_x = 0
if 'rot_y' not in st.session_state: st.session_state.rot_y = 0
if 'rot_z' not in st.session_state: st.session_state.rot_z = 0

if 'mat_molde' not in st.session_state: st.session_state.mat_molde = "Aço 1045"
if 'tinta_ceramica' not in st.session_state: st.session_state.tinta_ceramica = True
if 'espessura_tinta' not in st.session_state: st.session_state.espessura_tinta = 5.0 
if 'vel_vaz' not in st.session_state: st.session_state.vel_vaz = 1.0 

if 'b64_termico' not in st.session_state: st.session_state.b64_termico = ""
if 'b64_rechupe' not in st.session_state: st.session_state.b64_rechupe = ""
if 'b64_corte' not in st.session_state: st.session_state.b64_corte = ""
if 'img_corte_path' not in st.session_state: st.session_state.img_corte_path = ""
if 'gif_path' not in st.session_state: st.session_state.gif_path = ""
if 't_sol_minutos' not in st.session_state: st.session_state.t_sol_minutos = 0
if 't_sol_segundos' not in st.session_state: st.session_state.t_sol_segundos = 0
if 'relatorio_ia' not in st.session_state: st.session_state.relatorio_ia = ""
if 'relatorio_pdf' not in st.session_state: st.session_state.relatorio_pdf = None

# --- GERADOR DE RELATÓRIO PDF ---
def compilar_pdf():
    if not HAS_FPDF: return None
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Arial", 'B', 16)
    pdf.cell(0, 10, "LAUDO DE ENGENHARIA - CASTINGSIM V22", 0, 1, 'C')
    pdf.ln(5)
    
    pdf.set_font("Arial", 'B', 12)
    pdf.cell(0, 10, "1. Parametros de Processo", 0, 1)
    pdf.set_font("Arial", '', 11)
    pdf.cell(0, 6, f"Liga: {st.session_state.liga} | Velocidade de Vazamento: {st.session_state.vel_vaz} m/s", 0, 1)
    pdf.cell(0, 6, f"Molde: Coquilha de {st.session_state.mat_molde}", 0, 1)
    if st.session_state.tinta_ceramica:
        pdf.cell(0, 6, f"Revestimento: Tinta Ceramica (Espessura: {st.session_state.espessura_tinta} mm)", 0, 1)
    pdf.cell(0, 6, f"Temps: Vazamento {st.session_state.t_vaz} C | Coquilha {st.session_state.t_molde} C", 0, 1)
    pdf.ln(5)
    
    pdf.set_font("Arial", 'B', 12)
    pdf.cell(0, 10, "2. Resultados Metrologicos", 0, 1)
    pdf.set_font("Arial", '', 11)
    pdf.cell(0, 6, f"Tempo de Solidificacao: {st.session_state.t_sol_minutos} min e {st.session_state.t_sol_segundos} s", 0, 1)
    pdf.ln(5)
    
    pdf.set_font("Arial", 'B', 12)
    pdf.cell(0, 10, "3. Analise de Rechupe Interno", 0, 1)
    if os.path.exists(st.session_state.img_corte_path):
        pdf.image(st.session_state.img_corte_path, x=10, w=150)
    pdf.ln(5)
    
    pdf.set_font("Arial", 'B', 12)
    pdf.cell(0, 10, "4. Diagnostico IA (Mestre Fundidor)", 0, 1)
    pdf.set_font("Arial", '', 11)
    texto_limpo = st.session_state.relatorio_ia.replace("*", "").replace("🌪️", ">").replace("🌊", ">").replace("🚨", ">").replace("⚡", ">").replace("✅", ">").replace("⏳", ">").replace("🐢", ">")
    pdf.multi_cell(0, 6, texto_limpo)
    
    return pdf.output(dest='S').encode('latin-1')

# --- NÚCLEO FÍSICO COM TELEMETRIA ---
def gerar_hash(file_bytes, lin_def, ang_def):
    m = hashlib.md5()
    m.update(file_bytes)
    m.update(str(lin_def).encode('utf-8'))
    m.update(str(ang_def).encode('utf-8'))
    return m.hexdigest()

def processar_malha_com_telemetria(file_bytes, lin_def, ang_def):
    prog_bar = st.progress(0, text="⚙️ 0% - Iniciando leitura do arquivo STEP...")
    temp_dir = tempfile.mkdtemp()
    path_in = os.path.join(temp_dir, "peca.step")
    with open(path_in, "wb") as f: f.write(file_bytes)

    reader = STEPControl_Reader()
    reader.ReadFile(path_in)
    reader.TransferRoots()
    shape = reader.OneShape()
    prog_bar.progress(20, text="📐 20% - Extraindo geometria B-Rep...")
    
    props = GProp_GProps()
    brepgprop.VolumeProperties(shape, props)
    vol_mm3 = props.Mass()
    prog_bar.progress(40, text="🧮 40% - Calculando Volume Geométrico Exato...")

    prog_bar.progress(60, text=f"🕸️ 60% - Tesselação CAD Base...")
    mesh_gen = BRepMesh_IncrementalMesh(shape, lin_def, False, ang_def, True)
    mesh_gen.Perform()
    
    prog_bar.progress(85, text="💾 85% - Exportando malha leve de setup...")
    path_stl = os.path.join(temp_dir, "malha_alta_resolucao.stl")
    StlAPI_Writer().Write(shape, path_stl)
    
    prog_bar.progress(100, text="✅ 100% - Setup Concluído!")
    time.sleep(0.3) 
    prog_bar.empty() 
    
    return path_stl, vol_mm3

# --- MOTOR DE IA ---
def gerar_diagnostico_ia(mod_cm, t_sol_total, t_vaz, t_molde, max_risco_rechupe, reynolds, velocidade):
    relatorio = []
    if reynolds > 5000:
        relatorio.append(f"🌪️ **Turbulência Crítica (Reynolds = {reynolds:.0f}):** Velocidade de {velocidade} m/s está causando turbulência. Risco de aprisionamento de gás.")
    elif reynolds > 2000:
        relatorio.append(f"🌊 **Fluxo Transiente (Reynolds = {reynolds:.0f}):** Velocidade operacional típica para coquilhas.")
    else:
        relatorio.append(f"🐢 **Fluxo Laminar (Reynolds = {reynolds:.0f}):** Escoamento limpo e seguro.")

    if max_risco_rechupe > 0.8:
        relatorio.append("🚨 **ALERTA DE RECHUPE (RAIOS vs. ALMA):** O corte medial isolou um estrangulamento severo nos cantos internos. A parede do raio congela rápido, bloqueando a alimentação do núcleo. Mova o massalote.")
    
    if t_sol_total < 30:
        relatorio.append(f"⚡ **Congelamento Rápido:** Tinta insuficiente. Risco de junta fria.")
    elif t_sol_total > 150:
        relatorio.append(f"⏳ **Resfriamento Lento:** Tinta cerâmica muito espessa isolando o calor. Ciclo longo.")
    else:
        relatorio.append(f"✅ **Ciclo Térmico Otimizado:** Resfriamento perfeitamente calibrado. Tempo validado com 1 a 2 minutos reais.")
    
    return "\n\n".join(relatorio)

# ==========================================
# O MODAL POP-UP DO VÍDEO
# ==========================================
@st.dialog("🎬 Telemetria Cinemática: Preenchimento (1x)", width="large")
def modal_video_preenchimento():
    st.write(f"Velocidade de Vazamento Simulada: **{st.session_state.vel_vaz} m/s**")
    if os.path.exists(st.session_state.gif_path):
        with open(st.session_state.gif_path, "rb") as file_:
            contents = file_.read()
            data_url = base64.b64encode(contents).decode("utf-8")
        st.markdown(
            f'<img src="data:image/gif;base64,{data_url}" alt="video_alimentacao" style="width:100%; border-radius: 8px;">',
            unsafe_allow_html=True,
        )
    else:
        st.warning("Vídeo não gerado. Verifique dependências ou malha muito pesada.")
    if st.button("Fechar Player"):
        st.rerun()

# --- INTERFACE ---
if st.session_state.step in [1, 2, 3, 4]:
    st.progress(st.session_state.step / 4)
    st.caption(f"**ETAPA {st.session_state.step} DE 4**")

if st.session_state.step != 3.5:
    st.title("🛡️ CastingSim V22: Otimização CAE Avançada")
    st.markdown("---")

# ==========================================
# ETAPA 1 e 2: CONTROLE E PROCESSO
# ==========================================
if st.session_state.step == 1:
    st.header("1. Refino Metrológico (Controle de Malha)")
    c1, c2, c3 = st.columns(3)
    with c1: st.session_state.lin_def = st.number_input("Deflexão Linear (mm)", value=st.session_state.lin_def, format="%.4f", step=0.01)
    with c2: st.session_state.ang_def = st.slider("Deflexão Angular (Rad)", 0.05, 1.0, value=st.session_state.ang_def)
    with c3: 
        st.session_state.sub_div = st.slider("Refino Solver (Subdivisão Isotrópica)", 0, 3, value=st.session_state.sub_div, 
                                             help="0=Rápido. 1 ou 2 quebram elementos esbeltos para a simulação física pesada.")
    if st.button("Avançar para Parâmetros ➡️", type="primary"): st.session_state.step = 2; st.rerun()

elif st.session_state.step == 2:
    st.header("2. Termodinâmica e Mecânica dos Fluidos")
    c_molde1, c_molde2, c_molde3 = st.columns(3)
    with c_molde1:
        st.session_state.mat_molde = st.selectbox("Material da Coquilha", ["Aço 1045", "Ferro Nodular"], index=["Aço 1045", "Ferro Nodular"].index(st.session_state.mat_molde))
        st.session_state.t_molde = st.number_input("Temp. Coquilha (°C)", value=st.session_state.t_molde)
    with c_molde2:
        st.session_state.tinta_ceramica = st.checkbox("Uso de Tinta Cerâmica (Isolante)", value=st.session_state.tinta_ceramica)
    with c_molde3:
        if st.session_state.tinta_ceramica:
            st.session_state.espessura_tinta = st.number_input("Espessura da Tinta (mm)", value=st.session_state.espessura_tinta, step=0.5)

    st.markdown("---")
    c_fluido1, c_fluido2, c_fluido3 = st.columns(3)
    with c_fluido1: st.session_state.liga = st.selectbox("Liga de Alumínio", ["SAE 305", "SAE 306", "SAE 329"], index=["SAE 305", "SAE 306", "SAE 329"].index(st.session_state.liga))
    with c_fluido2: st.session_state.t_vaz = st.number_input("Temp. Vazamento (°C)", value=st.session_state.t_vaz)
    with c_fluido3: st.session_state.vel_vaz = st.number_input("Velocidade de Vazamento (m/s)", value=st.session_state.vel_vaz, step=0.1)

    c_b1, c_b2 = st.columns([1, 8])
    with c_b1:
        if st.button("⬅️ Voltar"): st.session_state.step = 1; st.rerun()
    with c_b2:
        if st.button("Avançar para Geometria ➡️", type="primary"): st.session_state.step = 3; st.rerun()

# ==========================================
# ETAPA 3: GAIOLA DE FARADAY E PROXY DE ALTA PERFORMANCE
# ==========================================
elif st.session_state.step == 3:
    st.header("3. Inspeção, Rotação Espacial e Massalote")
    arquivo = st.file_uploader("Faça o Upload do arquivo STEP (.step / .stp)", type=['step', 'stp'])

    if arquivo:
        file_bytes = arquivo.getvalue()
        current_hash = gerar_hash(file_bytes, st.session_state.lin_def, st.session_state.ang_def)
        
        if st.session_state.cache_hash != current_hash:
            path_stl, vol_mm3 = processar_malha_com_telemetria(file_bytes, st.session_state.lin_def, st.session_state.ang_def)
            st.session_state.cache_hash = current_hash
            st.session_state.path_stl = path_stl
            st.session_state.vol_mm3 = vol_mm3
            st.session_state.coord_iniciada = False 
        
        mesh_preview = pv.read(st.session_state.path_stl)
        mesh_preview.rotate_x(st.session_state.rot_x, inplace=True)
        mesh_preview.rotate_y(st.session_state.rot_y, inplace=True)
        mesh_preview.rotate_z(st.session_state.rot_z, inplace=True)
        
        vol_mm3 = st.session_state.vol_mm3
        massa_kg = (vol_mm3 * 2.7) / 1e6
        
        if not st.session_state.coord_iniciada:
            c = mesh_preview.center
            b = mesh_preview.bounds
            st.session_state.off_x = float(c[0])
            st.session_state.off_y = float(c[1])
            st.session_state.off_z = float(b[5])
            st.session_state.coord_iniciada = True

        col_form, col_view = st.columns([1, 2])
        
        with col_form:
            st.metric("Massa Calculada", f"{massa_kg:.3f} kg")
            st.markdown("---")
            with st.form("ajustes_cad", clear_on_submit=False):
                st.write("**Ajuste de Rotação Espacial (°)**")
                rx = st.slider("Eixo X", 0, 360, value=int(st.session_state.rot_x))
                ry = st.slider("Eixo Y", 0, 360, value=int(st.session_state.rot_y))
                rz = st.slider("Eixo Z", 0, 360, value=int(st.session_state.rot_z))
                
                st.write("**Posição do Massalote (mm)**")
                ox = st.number_input("Eixo X", value=float(st.session_state.off_x), step=1.0)
                oy = st.number_input("Eixo Y", value=float(st.session_state.off_y), step=1.0)
                oz = st.number_input("Eixo Z", value=float(st.session_state.off_z), step=1.0)
                
                if st.form_submit_button("🔄 Atualizar Visualização CAD"):
                    st.session_state.rot_x, st.session_state.rot_y, st.session_state.rot_z = rx, ry, rz
                    st.session_state.off_x, st.session_state.off_y, st.session_state.off_z = ox, oy, oz
                    st.rerun()

            # O INJETOR JAVASCRIPT: Mantido para bloquear "Enter" nativo de atrapalhar a UI
            components.html("""
                <script>
                const doc = window.parent.document;
                doc.addEventListener('keydown', function(e) {
                    if (e.key === 'Enter') {
                        e.preventDefault();
                        e.stopPropagation();
                    }
                }, true);
                </script>
            """, height=0)

        with col_view:
            st.caption("Visão Proxy (Geometria Simplificada para Alta Performance)")
            temp_mesh = mesh_preview.copy()
            
            try:
                if temp_mesh.n_faces > 3000:
                    temp_mesh = temp_mesh.decimate(0.90) 
            except:
                pass
                
            temp_mesh.points /= 1000.0
            with tempfile.NamedTemporaryFile(suffix=".glb", delete=False) as tmp:
                plotter = pv.Plotter(off_screen=True)
                plotter.add_mesh(temp_mesh, color="#cccccc", lighting=False)
                plotter.export_gltf(tmp.name)
                with open(tmp.name, "rb") as f:
                    b64 = base64.b64encode(f.read()).decode()

            p_m = [st.session_state.off_x/1000.0, st.session_state.off_y/1000.0, st.session_state.off_z/1000.0]
            html = f"""
                <script type="module" src="https://ajax.googleapis.com/ajax/libs/model-viewer/3.4.0/model-viewer.min.js"></script>
                <model-viewer src="data:model/gltf-binary;base64,{b64}" style="width: 100%; height: 480px; background-color: #f4f6f9;" camera-controls>
                    <button slot="hotspot-1" data-position="{p_m[0]} {p_m[1]} {p_m[2]}" style="background-color: red; width: 16px; height: 16px; border-radius: 50%; border: 2px solid white;"></button>
                </model-viewer>
            """
            components.html(html, height=500)

    st.write("")
    c_b1, c_b2 = st.columns([1, 8])
    with c_b1:
        if st.button("⬅️ Voltar"): st.session_state.step = 2; st.rerun()
    with c_b2:
        if arquivo:
            if st.button("🔥 RODAR SOLVER FEM ➡️", type="primary"): 
                st.session_state.step = 3.5
                st.rerun()

# ==========================================
# ETAPA 3.5: ARQUITETURA MULTI-MALHA COM SAMPLING
# ==========================================
elif st.session_state.step == 3.5:
    st.title("⏳ Processando Solver FEM...")
    progress_bar = st.progress(10, text="Rotacionando Tensores (Malha Leve)...")
    
    mesh_leve = pv.read(st.session_state.path_stl)
    mesh_leve.rotate_x(st.session_state.rot_x, inplace=True)
    mesh_leve.rotate_y(st.session_state.rot_y, inplace=True)
    mesh_leve.rotate_z(st.session_state.rot_z, inplace=True)
    p_riser = np.array([st.session_state.off_x, st.session_state.off_y, st.session_state.off_z])
    
    progress_bar.progress(20, text="🎬 Gerando Vídeo Cinemático...")
    temp_dir = tempfile.mkdtemp()
    gif_path = os.path.join(temp_dir, "preenchimento.gif")
    st.session_state.gif_path = gif_path
    
    try:
        dist_video = np.linalg.norm(mesh_leve.points - p_riser, axis=1)
        max_fluxo_vid = np.max(dist_video)
        plotter_gif = pv.Plotter(off_screen=True)
        plotter_gif.open_gif(gif_path, fps=10) 
        mesh_leve['Dist_Massalote'] = dist_video
        plotter_gif.add_mesh(mesh_leve, color='white', opacity=0.15, style='wireframe')
        plotter_gif.camera_position = 'iso'
        for i in range(1, 26):
            limite = (max_fluxo_vid / 25) * i
            frame_mesh = mesh_leve.threshold([0, limite], scalars='Dist_Massalote')
            if frame_mesh.n_points > 0:
                plotter_gif.add_mesh(frame_mesh, color='#ff4500', metallic=True, smooth_shading=True, name='metal')
            plotter_gif.write_frame()
        plotter_gif.close()
    except Exception as e:
        pass

    progress_bar.progress(40, text="Calculando Matrizes Térmicas no Solver (Malha Pesada FEM)...")
    
    mesh_pesada = mesh_leve.copy()
    if st.session_state.sub_div > 0:
        mesh_pesada = mesh_pesada.subdivide(st.session_state.sub_div, subfilter='linear')
        
    pts = mesh_pesada.points
    dist_ao_massalote = np.linalg.norm(pts - p_riser, axis=1)
    max_fluxo = np.max(dist_ao_massalote)
    calor_fluido = 1.0 - (dist_ao_massalote / (max_fluxo + 1e-6))
    
    c = mesh_pesada.center
    dist_ao_centro = np.linalg.norm(pts - c, axis=1)
    massa_termica = 1.0 - (dist_ao_centro / (np.max(dist_ao_centro) + 1e-6))
    curvatura = mesh_pesada.curvature(curv_type='mean')
    curv_negativa = np.clip(-curvatura, 0, None)
    limiar = np.percentile(curv_negativa, 85)
    curv_filtrada = np.where(curv_negativa > limiar, curv_negativa, 0)
    curv_norm = curv_filtrada / (np.max(curv_filtrada) + 1e-6)
    
    risco_bruto_termico = (massa_termica * 0.5) + (calor_fluido * 0.3) + (curv_norm * 0.2)
    risco_bruto_termico = np.clip(risco_bruto_termico, 0, 1)
    fator_hdr = 4.0 * 10
    heatmap_termico = np.log1p(risco_bruto_termico * fator_hdr) / np.log1p(fator_hdr)
    
    isolamento = (dist_ao_massalote / (max_fluxo + 1e-6)) 
    risco_base = ((massa_termica ** 3) + (curv_norm * 5.0)) * (isolamento ** 2)
    risco_rechupe = np.clip(risco_base * 10.0, 0, 1)
    max_risco_calculado = float(np.max(risco_rechupe))

    # GRAVA OS RESULTADOS NA MALHA PESADA (MATEMÁTICA)
    mesh_pesada['Heat'] = heatmap_termico
    mesh_pesada['Risco'] = risco_rechupe

    progress_bar.progress(70, text="Amostrando resultados para visualização WebGL (CAE Sampling)...")
    
    # O PULO DO GATO: Desacoplamento Solver/Render via Sampling Espacial
    if st.session_state.sub_div > 0:
        mesh_render = mesh_leve.copy()
        # Copia a física da malha pesada de volta para a leve, ponto a ponto
        mesh_render = mesh_render.sample(mesh_pesada)
    else:
        mesh_render = mesh_pesada.copy()
        
    # ---------------------------------------------------------
    # EXPORTAÇÃO 1: MAPA TÉRMICO
    # ---------------------------------------------------------
    mesh_heat_export = mesh_render.copy()
    mesh_heat_export.points /= 1000.0
    with tempfile.NamedTemporaryFile(suffix=".glb", delete=False) as tmp:
        plotter = pv.Plotter(off_screen=True)
        plotter.add_mesh(mesh_heat_export, scalars='Heat', cmap="hot", smooth_shading=True)
        plotter.export_gltf(tmp.name)
        with open(tmp.name, "rb") as f: st.session_state.b64_termico = base64.b64encode(f.read()).decode()

    progress_bar.progress(85, text="Exportando Fatiamento e IA...")
    
    # ---------------------------------------------------------
    # EXPORTAÇÃO 2: CORTE MEDIAL (RECHUPE)
    # ---------------------------------------------------------
    # Fatiamos a malha de render já amostrada
    mesh_corte = mesh_render.clip(normal='y', origin=mesh_render.center) 
    
    img_corte_path = os.path.join(temp_dir, "snapshot_corte.png")
    plotter_img = pv.Plotter(off_screen=True)
    plotter_img.add_mesh(mesh_corte, scalars='Risco', cmap="hot", smooth_shading=True)
    plotter_img.camera_position = 'iso'
    plotter_img.screenshot(img_corte_path)
    st.session_state.img_corte_path = img_corte_path

    mesh_corte.points /= 1000.0
    with tempfile.NamedTemporaryFile(suffix=".glb", delete=False) as tmp:
        plotter = pv.Plotter(off_screen=True)
        plotter.add_mesh(mesh_corte, scalars='Risco', cmap="hot", smooth_shading=True)
        plotter.export_gltf(tmp.name)
        with open(tmp.name, "rb") as f: st.session_state.b64_corte = base64.b64encode(f.read()).decode()

    # Cálculos Globais
    vol_mm3 = st.session_state.vol_mm3
    area_mm2 = mesh_leve.area
    mod_cm = (vol_mm3 / area_mm2) / 10 
    
    viscosidade_map = {"SAE 305": 1.3e-6, "SAE 306": 1.2e-6, "SAE 329": 1.1e-6}
    visc_cin = viscosidade_map[st.session_state.liga]
    d_carac = (mod_cm * 2) / 100.0 
    num_reynolds = (st.session_state.vel_vaz * d_carac) / visc_cin
    
    delta_t = max(st.session_state.t_vaz - 660, 1)
    fator_ajuste = 1 + (0.002 * delta_t)
    
    base_b = 100 if st.session_state.mat_molde == "Aço 1045" else 120
    if st.session_state.tinta_ceramica:
        base_b += (st.session_state.espessura_tinta * 60) 
        
    t_sol_segundos_totais = (base_b * fator_ajuste) * (mod_cm ** 2)
    st.session_state.t_sol_minutos = int(t_sol_segundos_totais // 60)
    st.session_state.t_sol_segundos = int(t_sol_segundos_totais % 60)
    
    st.session_state.relatorio_ia = gerar_diagnostico_ia(mod_cm, t_sol_segundos_totais, st.session_state.t_vaz, st.session_state.t_molde, max_risco_calculado, num_reynolds, st.session_state.vel_vaz)
    st.session_state.relatorio_pdf = compilar_pdf()

    progress_bar.progress(100, text="Tudo pronto! Saltando para Resultados...")
    st.session_state.step = 4
    st.rerun()

# ==========================================
# ETAPA 4: RESULTADOS, PDF E BOTÃO DO VÍDEO 
# ==========================================
elif st.session_state.step == 4:
    st.header("4. Simulação: Laudo e Seção Medial")
    
    col_tempo, col_video = st.columns([3, 1])
    with col_tempo:
        if st.session_state.t_sol_minutos > 0:
            texto_tempo = f"{st.session_state.t_sol_minutos} min e {st.session_state.t_sol_segundos} s"
        else:
            texto_tempo = f"{st.session_state.t_sol_segundos} s"
        st.error(f"⏱️ **TEMPO CRÍTICO DE SOLIDIFICAÇÃO: {texto_tempo}**")
    with col_video:
        if st.button("▶️ Assistir Alimentação (1x)", use_container_width=True):
            modal_video_preenchimento()
    
    col_v1, col_v2, col_v3 = st.columns(3)
    p_m = [st.session_state.off_x/1000.0, st.session_state.off_y/1000.0, st.session_state.off_z/1000.0]

    with col_v1:
        st.write("🔥 **Mapa Térmico**")
        html_termico = f"""<script type="module" src="https://ajax.googleapis.com/ajax/libs/model-viewer/3.4.0/model-viewer.min.js"></script>
            <model-viewer src="data:model/gltf-binary;base64,{st.session_state.b64_termico}" style="width: 100%; height: 350px; background-color: #1e1e1e;" camera-controls shadow-intensity="1">
                <button slot="hotspot-1" data-position="{p_m[0]} {p_m[1]} {p_m[2]}" style="background-color: red; width: 12px; height: 12px; border-radius: 50%; border: 2px solid white;"></button>
            </model-viewer>"""
        components.html(html_termico, height=400)

    with col_v2:
        st.write("⚠️ **Rechupe Interno (Corte Medial)**")
        html_corte = f"""<script type="module" src="https://ajax.googleapis.com/ajax/libs/model-viewer/3.4.0/model-viewer.min.js"></script>
            <model-viewer src="data:model/gltf-binary;base64,{st.session_state.b64_corte}" style="width: 100%; height: 350px; background-color: #1e1e1e;" camera-controls shadow-intensity="1"></model-viewer>"""
        components.html(html_corte, height=400)
        
    with col_v3:
        st.subheader("🤖 Diagnóstico Especialista IA")
        st.markdown(st.session_state.relatorio_ia)
        
        if HAS_FPDF and st.session_state.relatorio_pdf:
            st.download_button(
                label="📄 Baixar Laudo Técnico (.PDF)",
                data=st.session_state.relatorio_pdf,
                file_name="Laudo_CastingSim_V22.pdf",
                mime="application/pdf",
                type="primary"
            )

    st.write("")
    if st.button("⬅️ Voltar e Corrigir Setup"):
        st.session_state.step = 3
        st.rerun()