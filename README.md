# Sistema de Elevadores Distribuido 🏢

Sistema de simulación de elevadores inteligentes donde múltiples dispositivos físicos representan pisos de un edificio, y los teléfonos móviles actúan como usuarios que solicitan elevadores.

## Características

- **Servidor Central**: Flask + SocketIO para comunicación en tiempo real
- **Pisos Dinámicos**: Cada computadora que se conecta se convierte en un piso del edificio
- **Usuarios Móviles**: Los teléfonos escanean un QR y pueden solicitar elevadores
- **3 Elevadores**: A, B y C operan de forma independiente
- **Permisos**: Sistema de control de acceso por usuario
- **Persistencia**: El estado se guarda automáticamente

## Requisitos

- Python 3.8+
- Navegador web moderno
- Dispositivos en la misma red local

## Instalación

```bash
# Clonar o descargar el proyecto
cd elevator

# Crear entorno virtual (opcional pero recomendado)
python -m venv venv
source venv/bin/activate  # En Linux/Mac
# o: venv\Scripts\activate  # En Windows

# Instalar dependencias
pip install -r requirements.txt
```

## Uso

### 1. Iniciar el servidor

```bash
python app.py
```

El servidor mostrará:
- La IP y puerto del servidor
- Códigos QR en la consola para conectar dispositivos
- También puedes acceder a `http://IP:5000/qr` para ver los QR en el navegador

### 2. Conectar Pisos (Computadoras)

1. En cada computadora que quieras usar como piso, abre el navegador
2. Escanea el **QR #1** o ve a la URL base del servidor
3. Ingresa un nombre para identificar la computadora
4. Se asignará automáticamente un número de piso (0, 1, 2, 3...)

### 3. Conectar Usuarios (Teléfonos)

1. En tu teléfono, escanea el **QR #2** (o ve a `/telefono`)
2. Ingresa tu nombre de usuario
3. Selecciona un piso destino y presiona "Solicitar Elevador"

## Estructura del Proyecto

```
elevator/
├── app.py              # Servidor principal Flask+SocketIO
├── config.py           # Configuración del sistema
├── elevator.py         # Lógica de elevadores
├── floor_manager.py    # Gestión de pisos
├── user_manager.py     # Gestión de usuarios
├── requirements.txt    # Dependencias Python
├── data/
│   ├── permissions.json  # Permisos de usuarios
│   ├── users.json        # Estado de usuarios
│   └── state.json        # Estado del sistema
├── templates/
│   ├── floor.html      # Interfaz de piso
│   ├── phone.html      # Interfaz móvil
│   └── qr.html         # Página de códigos QR
└── static/
    ├── css/
    │   ├── floor.css   # Estilos piso
    │   └── phone.css   # Estilos móvil
    └── sounds/
        └── ding.mp3    # Sonido de llegada
```

## Configuración

Edita `config.py` para ajustar:

```python
NUM_ELEVATORS = 3         # Cantidad de elevadores
ELEVATOR_SPEED = 2        # Segundos por piso
DOOR_OPEN_TIME = 3        # Segundos que las puertas permanecen abiertas
SERVER_PORT = 5000        # Puerto del servidor
```

## Permisos de Usuario

Edita `data/permissions.json`:

```json
{
    "default": "all",
    "users": {
        "admin": "all",
        "juan": [0, 1, 2, 3],
        "invitado": [0]
    }
}
```

- `"all"`: Acceso a todos los pisos
- `[0, 1, 2]`: Acceso solo a pisos específicos

## Cómo Funciona

1. **Asignación de Pisos**: La primera computadora que se conecta es el Piso 0 (Lobby), la segunda es el Piso 1, etc.

2. **Solicitud de Elevador**: Cuando un usuario solicita ir a un piso:
   - El sistema asigna el elevador más cercano
   - El elevador primero va al piso del usuario
   - Luego lo lleva a su destino

3. **Movimiento**: Los elevadores se mueven cada 2 segundos (configurable)

4. **Reconexión**: Si un piso o usuario se desconecta, su estado se guarda y se restaura al reconectarse

## Notas

- Las puertas solo se abren visualmente en el piso donde está el elevador
- El sonido DING suena cuando un elevador llega a un piso
- Los permisos se filtran dinámicamente según los pisos que existan

## Licencia

MIT
