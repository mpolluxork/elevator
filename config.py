# -*- coding: utf-8 -*-
"""
Sistema de Elevadores Distribuido - Configuración
"""

# Número de elevadores (A, B, C)
NUM_ELEVATORS = 3

# Nombres de los elevadores
ELEVATOR_NAMES = ['A', 'B', 'C']

# Velocidad del elevador: segundos que tarda en moverse un piso
ELEVATOR_SPEED = 2

# Tiempo que permanecen abiertas las puertas (segundos)
DOOR_OPEN_TIME = 3

# Tiempo de espera antes de liberar un piso desconectado (segundos)
FLOOR_DISCONNECT_TIMEOUT = 300  # 5 minutos

# Puerto del servidor
SERVER_PORT = 5000

# Host del servidor (0.0.0.0 para permitir conexiones externas)
SERVER_HOST = '0.0.0.0'

# Intervalo de actualización del background worker (segundos)
UPDATE_INTERVAL = 2

# Directorios
DATA_DIR = 'data'
USERS_FILE = 'data/users.json'
STATE_FILE = 'data/state.json'
PERMISSIONS_FILE = 'data/permissions.json'
