from fastapi import FastAPI
from fastapi.responses import HTMLResponse, FileResponse
import sqlite3, uuid, os, zipfile
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import qrcode

app = FastAPI()

# DB
conn = sqlite3.connect("event.db", check_same_thread=False)
c = conn.cursor()
c.execute("CREATE TABLE IF NOT EXISTS invitados (codigo TEXT, nombre TEXT, tipo TEXT, usos INTEGER)")
conn.commit()

# CONFIG
def guardar_titulo(t):
    open("config.txt","w",encoding="utf-8").write(t)

def obtener_titulo():
    if not os.path.exists("config.txt"):
        return "NIGHT PARTY"
    return open("config.txt","r",encoding="utf-8").read()

# FUENTE
def font(size):
    try: return ImageFont.truetype("font.ttf", size)
    except:
        try: return ImageFont.truetype("arial.ttf", size)
        except: return ImageFont.load_default()

# AJUSTE TEXTO
def ajustar(draw,texto,ancho,max_size):
    s=max_size
    while s>20:
        f=font(s)
        w=draw.textbbox((0,0),texto,font=f)[2]
        if w<ancho-250: return f
        s-=4
    return f

# DIVIDIR NOMBRE
def dividir(nombre):
    p=nombre.split()
    if len(p)<=2: return [nombre]
    m=len(p)//2
    return [" ".join(p[:m])," ".join(p[m:])]

# GLOW
def glow(img,pos,texto,f,color,gcolor):
    capa=Image.new("RGBA",img.size,(0,0,0,0))
    d=ImageDraw.Draw(capa)
    d.text(pos,texto,font=f,fill=gcolor)
    capa=capa.filter(ImageFilter.GaussianBlur(8))
    img.paste(capa,(0,0),capa)
    ImageDraw.Draw(img).text(pos,texto,font=f,fill=color)

# CREAR INVITACION
def crear_invitacion(nombre,tipo,codigo):
    fondo=Image.open("fondo.png").convert("RGBA")
    w,h=fondo.size
    draw=ImageDraw.Draw(fondo)

    qr=qrcode.make(codigo).resize((320,320))
    qr_bg=Image.new("RGB",(360,360),"white")
    qr_bg.paste(qr,(20,20))
    fondo.paste(qr_bg,((w-360)//2,1400))

    folder=os.path.join("Invitaciones",tipo)
    os.makedirs(folder,exist_ok=True)

    t=obtener_titulo()
    f=ajustar(draw,t,w,100)
    x=(w-draw.textbbox((0,0),t,font=f)[2])//2
    glow(fondo,(x,150),t,f,"#FF00FF","#8A2BE2")

    lineas=dividir(nombre)
    y=730
    for i,l in enumerate(lineas):
        f=ajustar(draw,l,w,75)
        x=(w-draw.textbbox((0,0),l,font=f)[2])//2
        glow(fondo,(x,y+i*85),l,f,"#FFFFFF","#555555")

    f=ajustar(draw,tipo,w,60)
    x=(w-draw.textbbox((0,0),tipo,font=f)[2])//2
    if tipo=="VIP":
        glow(fondo,(x,950),tipo,f,"#FFD700","#AA8800")
    else:
        glow(fondo,(x,950),tipo,f,"#FFFFFF","#333333")

    txt="Código único - acceso limitado"
    f=ajustar(draw,txt,w,35)
    x=(w-draw.textbbox((0,0),txt,font=f)[2])//2
    draw.text((x,1050),txt,fill="#AAAAAA",font=f)

    n=nombre.replace(" ","_")
    path=os.path.join(folder,f"{n}_{codigo}.png")
    fondo.convert("RGB").save(path)
    return path

# API
@app.post("/crear")
def crear(nombre:str,tipo:str):
    codigo=str(uuid.uuid4())
    c.execute("INSERT INTO invitados VALUES (?,?,?,?)",(codigo,nombre,tipo,0))
    conn.commit()
    img=crear_invitacion(nombre,tipo,codigo)
    return {"imagen":img}

@app.post("/titulo")
def titulo(titulo:str):
    guardar_titulo(titulo)
    return {"ok":True}

@app.get("/lista")
def lista():
    c.execute("SELECT * FROM invitados")
    return c.fetchall()

@app.get("/validar/{codigo}")
def validar(codigo:str):
    c.execute("SELECT * FROM invitados WHERE codigo=?",(codigo,))
    d=c.fetchone()
    if not d: return {"status":"error"}
    if d[3]>=2: return {"status":"limite"}
    c.execute("UPDATE invitados SET usos=usos+1 WHERE codigo=?",(codigo,))
    conn.commit()
    return {"status":"ok","nombre":d[1],"tipo":d[2]}

@app.get("/descargar/{path:path}")
def descargar(path:str):
    return FileResponse(path)

@app.get("/zip")
def zip_all():
    zname="invitaciones.zip"
    with zipfile.ZipFile(zname,"w") as z:
        for r,_,files in os.walk("Invitaciones"):
            for f in files:
                z.write(os.path.join(r,f))
    return FileResponse(zname)

# PANEL PRO
@app.get("/",response_class=HTMLResponse)
def panel():
    return """
    <html>
    <head>
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <style>
    body{background:linear-gradient(#000,#1a001a);color:white;text-align:center;font-family:sans-serif}
    .card{background:rgba(255,255,255,0.05);padding:15px;margin:10px;border-radius:15px}
    input,select,button{padding:10px;margin:5px;border-radius:10px;border:none}
    button{background:#ff00ff;color:white}
    .vip{color:gold}
    </style>
    </head>
    <body>

    <h1>Panel Evento</h1>

    <div class="card">
    <input id="titulo" placeholder="Titulo evento">
    <button onclick="setT()">Guardar</button>
    </div>

    <div class="card">
    <input id="nombre" placeholder="Nombre">
    <select id="tipo"><option>NORMAL</option><option>VIP</option></select>
    <button onclick="crear()">Crear</button>
    </div>

    <div class="card">
    <button onclick="window.open('/zip')">Descargar todo</button>
    <button onclick="window.open('/scanner')">Escaner</button>
    </div>

    <div id="lista"></div>

    <script>
    async function setT(){
        let t=document.getElementById("titulo").value
        await fetch(`/titulo?titulo=${t}`,{method:"POST"})
    }

    async function crear(){
        let n=document.getElementById("nombre").value
        let t=document.getElementById("tipo").value
        let r=await fetch(`/crear?nombre=${n}&tipo=${t}`,{method:"POST"})
        let d=await r.json()
        window.open("/descargar/"+d.imagen)
    }
    </script>

    </body>
    </html>
    """

# ESCANER
@app.get("/scanner",response_class=HTMLResponse)
def scanner():
    return """
    <html>
    <head><script src="https://unpkg.com/html5-qrcode"></script></head>
    <body style="background:black;color:white;text-align:center">
    <h2>Escáner</h2>
    <div id="reader"></div>
    <script>
    function ok(code){
        fetch(`/validar/${code}`)
        .then(r=>r.json())
        .then(d=>{
            if(d.status=="ok"){alert("Bienvenido "+d.nombre)}
            else{alert("Error")}
        })
    }
    new Html5QrcodeScanner("reader",{fps:10,qrbox:250}).render(ok)
    </script>
    </body>
    </html>
    """