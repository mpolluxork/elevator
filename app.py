# -*- coding: utf-8 -*-
"""
Sistema de Elevadores Distribuido - Servidor Principal
"""

import os
import json
import socket
import threading
import time
from flask import Flask, render_template, request
from flask_socketio import SocketIO, emit, join_room, leave_room
import qrcode
from io import BytesIO
import base64

import config
from elevator import ElevatorManager, Direction, DoorState
from floor_manager import FloorManager
from user_manager import UserManager

# Inicialización de Flask y SocketIO
app = Flask(__name__)
app.config['SECRET_KEY'] = 'elevator-system-secret-key'
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading')

# Managers
elevator_manager = ElevatorManager()
floor_manager = FloorManager()
user_manager = UserManager()

# Flag para detener el worker
stop_worker = False


# ============================================================================
# UTILIDADES
# ============================================================================

def get_local_ip():
    """Obtiene la IP local del servidor."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def generate_qr_code(url: str) -> str:
    """Genera un código QR como base64."""
    qr = qrcode.QRCode(version=1, box_size=10, border=5)
    qr.add_data(url)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    
    buffer = BytesIO()
    img.save(buffer, format='PNG')
    buffer.seek(0)
    
    return base64.b64encode(buffer.getvalue()).decode()


def print_qr_console(url: str, label: str):
    """Imprime un QR en la consola usando caracteres ASCII."""
    qr = qrcode.QRCode(version=1, box_size=1, border=1)
    qr.add_data(url)
    qr.make(fit=True)
    
    print(f"\n{'='*50}")
    print(f"  {label}")
    print(f"  URL: {url}")
    print(f"{'='*50}")
    qr.print_ascii(invert=True)
    print()


def load_state():
    """Carga solo los usuarios (permisos) al iniciar. Pisos y elevadores empiezan frescos."""
    try:
        # Solo cargar usuarios - pisos y elevadores empiezan de cero cada reinicio
        if os.path.exists(config.USERS_FILE):
            with open(config.USERS_FILE, 'r') as f:
                users = json.load(f)
                if users:
                    user_manager.load_state(users)
    except (json.JSONDecodeError, IOError) as e:
        print(f"Error cargando estado: {e}")


def save_state():
    """Guarda el estado actual."""
    try:
        # Asegurar que el directorio existe
        os.makedirs(config.DATA_DIR, exist_ok=True)
        
        # Guardar estado del sistema
        state = {
            'elevators': elevator_manager.get_state(),
            'floors': floor_manager.get_saveable_state()
        }
        with open(config.STATE_FILE, 'w') as f:
            json.dump(state, f, indent=2)
        
        # Guardar usuarios
        with open(config.USERS_FILE, 'w') as f:
            json.dump(user_manager.get_saveable_state(), f, indent=2)
    except IOError as e:
        print(f"Error guardando estado: {e}")


def get_full_state() -> dict:
    """Obtiene el estado completo del sistema."""
    return {
        'elevators': elevator_manager.get_state(),
        'floors': floor_manager.get_state(),
        'users': user_manager.get_state()
    }


def broadcast_state():
    """Envía el estado actual a todos los clientes."""
    state = get_full_state()
    socketio.emit('state_update', state)


# ============================================================================
# BACKGROUND WORKER - Movimiento de elevadores
# ============================================================================

def elevator_worker():
    """Proceso en segundo plano que mueve los elevadores."""
    global stop_worker
    
    while not stop_worker:
        time.sleep(config.UPDATE_INTERVAL)
        
        if stop_worker:
            break
        
        # Obtener pisos disponibles
        available_floors = floor_manager.get_available_floors()
        
        # Procesar un tick de los elevadores
        events = elevator_manager.process_tick(available_floors)
        
        # Procesar eventos
        for event in events:
            if event['type'] == 'arrived':
                handle_elevator_arrival(event)
        
        # Broadcast del nuevo estado
        socketio.emit('state_update', get_full_state())
        
        # Guardar estado periódicamente
        save_state()


def handle_elevator_arrival(event: dict):
    """Maneja la llegada de un elevador a un piso."""
    elevator_name = event['elevator']
    floor = event['floor']
    
    # Notificar al piso específico que el elevador llegó
    floor_obj = floor_manager.get_floor_by_number(floor)
    if floor_obj and floor_obj.connected:
        socketio.emit('elevator_arrived', {
            'elevator': elevator_name,
            'floor': floor
        }, room=floor_obj.sid)
    
    # Procesar usuarios esperando en este piso
    waiting_users = user_manager.get_users_waiting_for_elevator(elevator_name, floor)
    for user in waiting_users:
        # Marcar que subieron al elevador
        user_manager.mark_user_picked_up(user.name)
        
        # Agregar destino del usuario a la cola del elevador
        if user.pending_request:
            destination = user.pending_request['destination']
            elevator = elevator_manager.get_elevator(elevator_name)
            if elevator:
                elevator.add_destination(destination)
                elevator.add_passenger(user.name)
        
        # Notificar al usuario
        if user.sid:
            socketio.emit('elevator_pickup', {
                'elevator': elevator_name,
                'message': f'¡Has subido al elevador {elevator_name}!'
            }, room=user.sid)
    
    # Procesar usuarios que llegan a su destino
    arriving_users = user_manager.get_users_in_elevator(elevator_name, floor)
    for user in arriving_users:
        # Actualizar piso del usuario
        user_manager.update_user_floor(user.name, floor)
        user_manager.clear_pending_request(user.name)
        
        # Remover del elevador
        elevator = elevator_manager.get_elevator(elevator_name)
        if elevator:
            elevator.remove_passenger(user.name)
        
        # Notificar al usuario
        if user.sid:
            socketio.emit('arrived_destination', {
                'floor': floor,
                'message': f'¡Has llegado al piso {floor}!'
            }, room=user.sid)


# ============================================================================
# RUTAS HTTP
# ============================================================================

@app.route('/')
def index():
    """Página para computadoras (pisos)."""
    return render_template('floor.html')


@app.route('/telefono')
def phone():
    """Página para teléfonos (usuarios)."""
    return render_template('phone.html')


@app.route('/qr')
def qr_codes():
    """Página que muestra los códigos QR."""
    local_ip = get_local_ip()
    floor_url = f"http://{local_ip}:{config.SERVER_PORT}/"
    phone_url = f"http://{local_ip}:{config.SERVER_PORT}/telefono"
    
    return render_template('qr.html',
        floor_url=floor_url,
        phone_url=phone_url,
        floor_qr=generate_qr_code(floor_url),
        phone_qr=generate_qr_code(phone_url)
    )


@app.route('/manager')
def manager():
    """Panel de administración de usuarios y permisos."""
    return render_template('manager.html')


# ============================================================================
# EVENTOS SOCKETIO - Conexión/Desconexión
# ============================================================================

@socketio.on('connect')
def handle_connect():
    """Maneja una nueva conexión."""
    print(f"[CONNECT] Nueva conexión: {request.sid}")


@socketio.on('disconnect')
def handle_disconnect():
    """Maneja una desconexión."""
    sid = request.sid
    
    # Verificar si era un piso
    floor_num = floor_manager.disconnect_floor(sid)
    if floor_num is not None:
        print(f"[DISCONNECT] Piso {floor_num} desconectado")
        broadcast_state()
        save_state()
        return
    
    # Verificar si era un usuario
    username = user_manager.disconnect_user(sid)
    if username:
        print(f"[DISCONNECT] Usuario {username} desconectado")
        save_state()


# ============================================================================
# EVENTOS SOCKETIO - Pisos (Computadoras)
# ============================================================================

@socketio.on('register_floor')
def handle_register_floor(data):
    """Registra una computadora como piso."""
    name = data.get('name', f'Computadora-{request.sid[:8]}')
    sid = request.sid
    
    floor_number = floor_manager.register_floor(name, sid)
    
    print(f"[FLOOR] Registrado: {name} como Piso {floor_number}")
    
    # Unir a la room del piso
    join_room(f'floor_{floor_number}')
    
    # Enviar confirmación
    emit('floor_assigned', {
        'floor_number': floor_number,
        'name': name,
        'message': f'Asignado como Piso {floor_number}'
    })
    
    # Broadcast a todos
    broadcast_state()
    save_state()


# ============================================================================
# EVENTOS SOCKETIO - Usuarios (Teléfonos)
# ============================================================================

@socketio.on('register_user')
def handle_register_user(data):
    """Registra un teléfono como usuario."""
    name = data.get('name', '').strip()
    
    if not name:
        emit('error', {'message': 'Nombre de usuario requerido'})
        return
    
    sid = request.sid
    user = user_manager.register_user(name, sid)
    
    # Obtener pisos permitidos (filtrados por existentes)
    available_floors = floor_manager.get_available_floors()
    allowed_floors = user_manager.get_allowed_floors(user, available_floors)
    
    print(f"[USER] Registrado: {name} en Piso {user.current_floor}")
    
    # Enviar confirmación
    emit('user_registered', {
        'name': user.name,
        'current_floor': user.current_floor,
        'permissions': user.permissions,
        'allowed_floors': allowed_floors,
        'message': f'Bienvenido {name}! Estás en el Piso {user.current_floor}'
    })
    
    # Enviar estado completo
    emit('state_update', get_full_state())
    save_state()


@socketio.on('request_elevator')
def handle_request_elevator(data):
    """Procesa una solicitud de elevador."""
    sid = request.sid
    user = user_manager.get_user_by_sid(sid)
    
    if not user:
        emit('error', {'message': 'Usuario no registrado'})
        return
    
    origin = data.get('origin', user.current_floor)
    destination = data.get('destination')
    
    if destination is None:
        emit('error', {'message': 'Destino no especificado'})
        return
    
    # Validar que el destino existe
    available_floors = floor_manager.get_available_floors()
    if destination not in available_floors:
        if not floor_manager.is_floor_available(destination):
            if destination in floor_manager.get_all_floors():
                emit('error', {'message': f'Piso {destination} está fuera de servicio'})
            else:
                emit('error', {'message': f'Piso {destination} no existe'})
        return
    
    # Validar permisos
    if not user.has_permission(destination):
        emit('error', {'message': f'No tienes acceso al piso {destination}'})
        return
    
    # Asignar elevador más cercano
    elevator_name = elevator_manager.assign_elevator(origin, available_floors)
    if not elevator_name:
        emit('error', {'message': 'No hay elevadores disponibles'})
        return
    
    elevator = elevator_manager.get_elevator(elevator_name)
    
    # Agregar el piso de origen a la cola del elevador
    elevator.add_destination(origin)
    
    # Guardar la solicitud pendiente del usuario
    user_manager.set_pending_request(user.name, origin, destination, elevator_name)
    
    print(f"[REQUEST] {user.name}: Piso {origin} → Piso {destination}, Elevador {elevator_name}")
    
    # Notificar al usuario
    emit('elevator_assigned', {
        'elevator': elevator_name,
        'current_floor': elevator.current_floor,
        'direction': elevator.direction.value,
        'origin': origin,
        'destination': destination,
        'message': f'Elevador {elevator_name} asignado. Actualmente en piso {elevator.current_floor}'
    })
    
    # Broadcast del nuevo estado
    broadcast_state()
    save_state()


@socketio.on('update_origin')
def handle_update_origin(data):
    """Actualiza el piso de origen de un usuario (para casos donde se mueve manualmente)."""
    sid = request.sid
    user = user_manager.get_user_by_sid(sid)
    
    if not user:
        emit('error', {'message': 'Usuario no registrado'})
        return
    
    new_floor = data.get('floor')
    if new_floor is not None:
        user_manager.update_user_floor(user.name, new_floor)
        emit('floor_updated', {
            'floor': new_floor,
            'message': f'Ahora estás en el piso {new_floor}'
        })
        save_state()


# ============================================================================
# EVENTOS SOCKETIO - Administración
# ============================================================================

@socketio.on('get_permissions')
def handle_get_permissions():
    """Obtiene la configuración actual de permisos."""
    permissions = user_manager.get_permissions_config()
    users_state = user_manager.get_state()
    floors = list(floor_manager.get_available_floors())
    
    emit('permissions_data', {
        'permissions': permissions,
        'users': users_state,
        'floors': sorted(floors)
    })


@socketio.on('update_user_permission')
def handle_update_user_permission(data):
    """Actualiza los permisos de un usuario."""
    username = data.get('username', '').strip()
    permissions = data.get('permissions')  # 'all' o lista de pisos
    
    if not username:
        emit('error', {'message': 'Nombre de usuario requerido'})
        return
    
    if user_manager.update_permission(username, permissions):
        print(f"[ADMIN] Permisos actualizados: {username} = {permissions}")
        emit('permission_updated', {
            'username': username,
            'permissions': permissions,
            'message': f'Permisos de {username} actualizados'
        })
        # Broadcast a todos para actualizar estado
        broadcast_state()
    else:
        emit('error', {'message': 'Error al guardar permisos'})


@socketio.on('delete_user_permission')
def handle_delete_user_permission(data):
    """Elimina la configuración de permisos específica de un usuario."""
    username = data.get('username', '').strip()
    
    if not username:
        emit('error', {'message': 'Nombre de usuario requerido'})
        return
    
    if user_manager.delete_permission(username):
        print(f"[ADMIN] Permisos eliminados: {username}")
        emit('permission_deleted', {
            'username': username,
            'message': f'Configuración de {username} eliminada (usará permisos por defecto)'
        })
        broadcast_state()
    else:
        emit('error', {'message': f'Usuario {username} no tiene permisos específicos configurados'})


@socketio.on('update_default_permission')
def handle_update_default_permission(data):
    """Actualiza los permisos por defecto."""
    permissions = data.get('permissions')  # 'all' o lista de pisos
    
    if user_manager.set_default_permission(permissions):
        print(f"[ADMIN] Permisos por defecto actualizados: {permissions}")
        emit('default_permission_updated', {
            'permissions': permissions,
            'message': 'Permisos por defecto actualizados'
        })
    else:
        emit('error', {'message': 'Error al guardar permisos por defecto'})


# ============================================================================
# INICIO DEL SERVIDOR
# ============================================================================

def main():
    global stop_worker
    
    # Crear directorio de datos si no existe
    os.makedirs(config.DATA_DIR, exist_ok=True)
    
    # Cargar estado previo
    load_state()
    
    # Obtener IP local
    local_ip = get_local_ip()
    
    # Mostrar información del servidor
    print("\n" + "="*60)
    print("  SISTEMA DE ELEVADORES DISTRIBUIDO")
    print("="*60)
    print(f"\n  Servidor: http://{local_ip}:{config.SERVER_PORT}")
    print(f"  QR Codes: http://{local_ip}:{config.SERVER_PORT}/qr")
    print("\n" + "-"*60)
    
    # Mostrar QR codes en consola
    floor_url = f"http://{local_ip}:{config.SERVER_PORT}/"
    phone_url = f"http://{local_ip}:{config.SERVER_PORT}/telefono"
    
    print_qr_console(floor_url, "QR #1 - PISOS (Computadoras)")
    print_qr_console(phone_url, "QR #2 - USUARIOS (Teléfonos)")
    
    # Iniciar worker de elevadores
    worker_thread = threading.Thread(target=elevator_worker, daemon=True)
    worker_thread.start()
    
    print("\n[INFO] Worker de elevadores iniciado")
    print("[INFO] Presiona Ctrl+C para detener el servidor\n")
    
    try:
        # Iniciar servidor
        socketio.run(app, host=config.SERVER_HOST, port=config.SERVER_PORT, debug=False)
    except KeyboardInterrupt:
        print("\n[INFO] Deteniendo servidor...")
        stop_worker = True
        save_state()
        print("[INFO] Estado guardado. ¡Hasta luego!")


if __name__ == '__main__':
    main()
