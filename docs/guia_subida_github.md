# Guia para subir el proyecto a GitHub

## Carpeta que se debe subir

Usar esta carpeta como repositorio:

```text
C:\Users\invitado1\Desktop\GEOINFORMACION EN LA WEB\PROYECTO_FINAL-20260522\plataforma_riesgo_chaira
```

No subir la copia servida por Apache:

```text
C:\www-geo\proyecto_final_riesgo_chaira
```

Esa carpeta es solo la copia usada para abrir el visor desde `localhost:90`.

## Opcion recomendada: GitHub Desktop

1. Abrir GitHub Desktop.
2. Iniciar sesion con la cuenta de GitHub.
3. Ir a `File > Add local repository`.
4. Seleccionar la carpeta:

```text
C:\Users\invitado1\Desktop\GEOINFORMACION EN LA WEB\PROYECTO_FINAL-20260522\plataforma_riesgo_chaira
```

5. Si GitHub Desktop pregunta si deseas crear un repositorio en esa carpeta, aceptar.
6. Revisar que aparezcan archivos como:
   - `README.md`
   - `.gitignore`
   - `backend/app.py`
   - `frontend/index.html`
   - `frontend/js/app.js`
   - `sql/`
   - `docs/`
   - `geodata/datos_reales/`
7. Escribir un mensaje de commit, por ejemplo:

```text
Proyecto final riesgo territorial Cartagena del Chaira
```

8. Presionar `Commit to main`.
9. Presionar `Publish repository`.
10. Nombre sugerido:

```text
plataforma-riesgo-chaira
```

11. Dejar el repositorio como publico o privado segun lo que solicite el docente.

## Opcion por consola

Esta opcion requiere tener instalado Git.

```powershell
cd "C:\Users\invitado1\Desktop\GEOINFORMACION EN LA WEB\PROYECTO_FINAL-20260522\plataforma_riesgo_chaira"
git init
git add .
git status
git commit -m "Proyecto final riesgo territorial Cartagena del Chaira"
git branch -M main
git remote add origin https://github.com/TU_USUARIO/plataforma-riesgo-chaira.git
git push -u origin main
```

Antes de ejecutar `git remote add origin`, crear el repositorio vacio en GitHub.

## Archivos grandes

El proyecto incluye datos reales en:

```text
geodata/datos_reales/
```

Ningun archivo individual supera 100 MB, por lo que GitHub puede recibirlos.
La carpeta duplicada `gee/riesgo_chaira_gee/` esta excluida en `.gitignore` para evitar subir dos veces las mismas exportaciones.

## Verificacion antes de entregar

Probar en la maquina virtual:

```text
http://localhost:90/www-geo/proyecto_final_riesgo_chaira/frontend/index.html
http://localhost:5000/api/health
```

En el informe o entrega, indicar que el backend Flask debe iniciarse desde:

```bash
cd /var/www/html/www-geo/proyecto_final_riesgo_chaira/backend
export DB_HOST=127.0.0.1
export DB_PORT=5432
export DB_NAME=riesgo_chaira
export DB_USER=user
export DB_PASSWORD='user'
python3 app.py
```
