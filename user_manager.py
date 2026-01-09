# -*- coding: utf-8 -*-
"""
Sistema de Elevadores Distribuido - Gestión de Usuarios
"""

from dataclasses import dataclass, field
from typing import Optional, Set, Dict, List, Union
from datetime import datetime
import json
import os
import config


@dataclass
class User:
    """Representa un usuario del sistema (teléfono conectado)."""
    name: str
    current_floor: int = 0
    permissions: Union[List[int], str] = field(default_factory=lambda: 'all')  # 'all' o lista de pisos
    sid: str = ''  # Socket ID actual
    connected: bool = False
    last_seen: datetime = field(default_factory=datetime.now)
    # Estado de solicitud actual
    pending_request: Optional[dict] = None  # {origin, destination, elevator}
    
    def to_dict(self) -> dict:
        return {
            'name': self.name,
            'current_floor': self.current_floor,
            'permissions': self.permissions,
            'connected': self.connected,
            'last_seen': self.last_seen.isoformat(),
            'pending_request': self.pending_request
        }
    
    def has_permission(self, floor: int) -> bool:
        """Verifica si el usuario tiene permiso para acceder a un piso."""
        if self.permissions == 'all':
            return True
        return floor in self.permissions


class UserManager:
    """Gestiona los usuarios del sistema (teléfonos conectados)."""
    
    def __init__(self):
        self.users: Dict[str, User] = {}
        self.sid_to_user: Dict[str, str] = {}  # Socket ID -> nombre de usuario
        self._load_permissions()
    
    def _load_permissions(self):
        """Carga las configuraciones de permisos desde archivo."""
        self.default_permissions: Union[List[int], str] = 'all'
        self.user_permissions: Dict[str, Union[List[int], str]] = {}
        
        if os.path.exists(config.PERMISSIONS_FILE):
            try:
                with open(config.PERMISSIONS_FILE, 'r') as f:
                    data = json.load(f)
                    self.default_permissions = data.get('default', 'all')
                    self.user_permissions = data.get('users', {})
            except (json.JSONDecodeError, IOError):
                pass
    
    def _get_user_permissions(self, username: str) -> Union[List[int], str]:
        """Obtiene los permisos para un usuario específico."""
        if username in self.user_permissions:
            return self.user_permissions[username]
        return self.default_permissions
    
    def register_user(self, name: str, sid: str) -> User:
        """
        Registra un usuario o lo reconecta si ya existe.
        Retorna el objeto User.
        """
        if name in self.users:
            # Reconexión - restaurar estado
            user = self.users[name]
            user.sid = sid
            user.connected = True
            user.last_seen = datetime.now()
        else:
            # Nuevo usuario
            permissions = self._get_user_permissions(name)
            user = User(
                name=name,
                current_floor=0,  # Todos empiezan en lobby
                permissions=permissions,
                sid=sid,
                connected=True
            )
            self.users[name] = user
        
        self.sid_to_user[sid] = name
        return user
    
    def disconnect_user(self, sid: str) -> Optional[str]:
        """
        Marca un usuario como desconectado.
        Retorna el nombre del usuario afectado, o None si no se encontró.
        """
        if sid not in self.sid_to_user:
            return None
        
        username = self.sid_to_user[sid]
        if username in self.users:
            self.users[username].connected = False
            self.users[username].last_seen = datetime.now()
            self.users[username].sid = ''
        
        del self.sid_to_user[sid]
        return username
    
    def get_user_by_sid(self, sid: str) -> Optional[User]:
        """Obtiene un usuario por su socket ID."""
        if sid in self.sid_to_user:
            username = self.sid_to_user[sid]
            return self.users.get(username)
        return None
    
    def get_user_by_name(self, name: str) -> Optional[User]:
        """Obtiene un usuario por su nombre."""
        return self.users.get(name)
    
    def get_allowed_floors(self, user: User, existing_floors: Set[int]) -> List[int]:
        """
        Obtiene la lista de pisos permitidos para un usuario,
        filtrados por los pisos que actualmente existen.
        """
        if user.permissions == 'all':
            return sorted(existing_floors)
        
        # Intersección entre permisos y pisos existentes
        allowed = set(user.permissions) & existing_floors
        return sorted(allowed)
    
    def update_user_floor(self, name: str, floor: int) -> bool:
        """Actualiza el piso actual de un usuario."""
        if name not in self.users:
            return False
        self.users[name].current_floor = floor
        return True
    
    def set_pending_request(self, name: str, origin: int, destination: int, elevator: str):
        """Establece una solicitud pendiente para un usuario."""
        if name in self.users:
            self.users[name].pending_request = {
                'origin': origin,
                'destination': destination,
                'elevator': elevator,
                'picked_up': False
            }
    
    def clear_pending_request(self, name: str):
        """Limpia la solicitud pendiente de un usuario."""
        if name in self.users:
            self.users[name].pending_request = None
    
    def get_users_at_floor(self, floor: int) -> List[User]:
        """Obtiene todos los usuarios en un piso específico."""
        return [
            user for user in self.users.values()
            if user.current_floor == floor and user.connected
        ]
    
    def get_users_waiting_for_elevator(self, elevator_name: str, floor: int) -> List[User]:
        """Obtiene usuarios esperando un elevador específico en un piso."""
        results = []
        for user in self.users.values():
            if (user.pending_request and 
                user.pending_request['elevator'] == elevator_name and
                user.pending_request['origin'] == floor and
                not user.pending_request['picked_up']):
                results.append(user)
        return results
    
    def get_users_in_elevator(self, elevator_name: str, destination: int) -> List[User]:
        """Obtiene usuarios que están en un elevador y van a un destino específico."""
        results = []
        for user in self.users.values():
            if (user.pending_request and
                user.pending_request['elevator'] == elevator_name and
                user.pending_request['destination'] == destination and
                user.pending_request['picked_up']):
                results.append(user)
        return results
    
    def mark_user_picked_up(self, name: str):
        """Marca que un usuario ha subido al elevador."""
        if name in self.users and self.users[name].pending_request:
            self.users[name].pending_request['picked_up'] = True
    
    def get_state(self) -> dict:
        """Retorna el estado de todos los usuarios."""
        return {
            name: user.to_dict()
            for name, user in self.users.items()
        }
    
    def get_connected_users(self) -> List[User]:
        """Retorna lista de usuarios conectados."""
        return [user for user in self.users.values() if user.connected]
    
    def load_state(self, state: dict):
        """Carga el estado de usuarios desde un diccionario."""
        for name, data in state.items():
            permissions = data.get('permissions', 'all')
            self.users[name] = User(
                name=name,
                current_floor=data.get('current_floor', 0),
                permissions=permissions,
                connected=False,  # Se marcan como desconectados hasta reconexión
                last_seen=datetime.fromisoformat(data.get('last_seen', datetime.now().isoformat()))
            )
    
    def get_saveable_state(self) -> dict:
        """Retorna el estado que debe persistirse."""
        return {
            name: {
                'current_floor': user.current_floor,
                'permissions': user.permissions,
                'last_seen': user.last_seen.isoformat()
            }
            for name, user in self.users.items()
        }
    
    def get_permissions_config(self) -> dict:
        """Retorna la configuración completa de permisos."""
        self._load_permissions()  # Recargar desde archivo
        return {
            'default': self.default_permissions,
            'users': self.user_permissions
        }
    
    def save_permissions(self):
        """Guarda la configuración de permisos en archivo."""
        try:
            os.makedirs(os.path.dirname(config.PERMISSIONS_FILE), exist_ok=True)
            data = {
                'default': self.default_permissions,
                'users': self.user_permissions
            }
            with open(config.PERMISSIONS_FILE, 'w') as f:
                json.dump(data, f, indent=4)
            return True
        except IOError as e:
            print(f"Error guardando permisos: {e}")
            return False
    
    def update_permission(self, username: str, permissions: Union[List[int], str]) -> bool:
        """Actualiza los permisos de un usuario específico."""
        self.user_permissions[username] = permissions
        # Si el usuario ya está registrado, actualizar su objeto también
        if username in self.users:
            self.users[username].permissions = permissions
        return self.save_permissions()
    
    def delete_permission(self, username: str) -> bool:
        """Elimina la configuración de permisos específica de un usuario."""
        if username in self.user_permissions:
            del self.user_permissions[username]
            # Si el usuario existe, aplicar permisos por defecto
            if username in self.users:
                self.users[username].permissions = self.default_permissions
            return self.save_permissions()
        return False
    
    def set_default_permission(self, permissions: Union[List[int], str]) -> bool:
        """Establece los permisos por defecto para nuevos usuarios."""
        self.default_permissions = permissions
        return self.save_permissions()
