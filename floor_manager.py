# -*- coding: utf-8 -*-
"""
Sistema de Elevadores Distribuido - Gestión de Pisos
"""

from dataclasses import dataclass, field
from typing import Optional, Set, Dict
from datetime import datetime
import config


@dataclass
class Floor:
    """Representa un piso del edificio (computadora conectada)."""
    number: int
    name: str
    sid: str  # Socket ID
    connected: bool = True
    last_seen: datetime = field(default_factory=datetime.now)
    
    def to_dict(self) -> dict:
        return {
            'number': self.number,
            'name': self.name,
            'connected': self.connected,
            'last_seen': self.last_seen.isoformat()
        }


class FloorManager:
    """Gestiona los pisos del edificio (computadoras conectadas)."""
    
    def __init__(self):
        # Mapeo de número de piso a Floor
        self.floors: Dict[int, Floor] = {}
        # Mapeo de nombre de computadora a número de piso (para reconexión)
        self.name_to_floor: Dict[str, int] = {}
        # Mapeo de socket ID a número de piso
        self.sid_to_floor: Dict[str, int] = {}
        # Siguiente número de piso disponible
        self.next_floor_number: int = 0
    
    def register_floor(self, name: str, sid: str) -> int:
        """
        Registra una computadora como piso.
        Si el nombre ya existía antes, le reasigna el mismo número de piso.
        Retorna el número de piso asignado.
        """
        # Verificar si este nombre ya tenía un piso asignado
        if name in self.name_to_floor:
            floor_number = self.name_to_floor[name]
            # Reconexión - restaurar el piso
            if floor_number in self.floors:
                floor = self.floors[floor_number]
                floor.connected = True
                floor.sid = sid
                floor.last_seen = datetime.now()
            else:
                # El piso fue eliminado, recrearlo
                self.floors[floor_number] = Floor(
                    number=floor_number,
                    name=name,
                    sid=sid
                )
        else:
            # Nueva computadora - asignar siguiente número disponible
            floor_number = self._get_next_available_floor()
            self.floors[floor_number] = Floor(
                number=floor_number,
                name=name,
                sid=sid
            )
            self.name_to_floor[name] = floor_number
        
        self.sid_to_floor[sid] = floor_number
        return floor_number
    
    def _get_next_available_floor(self) -> int:
        """Obtiene el siguiente número de piso disponible."""
        # Buscar el primer número no usado
        floor_number = 0
        while floor_number in self.floors or floor_number in self.name_to_floor.values():
            floor_number += 1
        return floor_number
    
    def disconnect_floor(self, sid: str) -> Optional[int]:
        """
        Marca un piso como desconectado.
        Retorna el número de piso afectado, o None si no se encontró.
        """
        if sid not in self.sid_to_floor:
            return None
        
        floor_number = self.sid_to_floor[sid]
        if floor_number in self.floors:
            self.floors[floor_number].connected = False
            self.floors[floor_number].last_seen = datetime.now()
        
        del self.sid_to_floor[sid]
        return floor_number
    
    def get_floor_by_sid(self, sid: str) -> Optional[Floor]:
        """Obtiene un piso por su socket ID."""
        if sid in self.sid_to_floor:
            floor_number = self.sid_to_floor[sid]
            return self.floors.get(floor_number)
        return None
    
    def get_floor_by_number(self, number: int) -> Optional[Floor]:
        """Obtiene un piso por su número."""
        return self.floors.get(number)
    
    def get_available_floors(self) -> Set[int]:
        """Retorna el conjunto de pisos disponibles (conectados)."""
        return {
            floor.number 
            for floor in self.floors.values() 
            if floor.connected
        }
    
    def get_all_floors(self) -> Set[int]:
        """Retorna el conjunto de todos los pisos (conectados o no)."""
        return set(self.floors.keys())
    
    def get_floor_count(self) -> int:
        """Retorna la cantidad de pisos conectados."""
        return sum(1 for f in self.floors.values() if f.connected)
    
    def get_state(self) -> dict:
        """Retorna el estado de todos los pisos."""
        return {
            'floors': {
                num: floor.to_dict() 
                for num, floor in self.floors.items()
            },
            'total_floors': len(self.floors),
            'connected_floors': self.get_floor_count(),
            'available_floors': list(self.get_available_floors())
        }
    
    def is_floor_available(self, floor_number: int) -> bool:
        """Verifica si un piso está disponible (existe y está conectado)."""
        floor = self.floors.get(floor_number)
        return floor is not None and floor.connected
    
    def get_floor_sid(self, floor_number: int) -> Optional[str]:
        """Obtiene el socket ID de un piso específico."""
        floor = self.floors.get(floor_number)
        if floor and floor.connected:
            return floor.sid
        return None
    
    def load_state(self, state: dict):
        """Carga el estado de pisos desde un diccionario."""
        if 'name_to_floor' in state:
            self.name_to_floor = state['name_to_floor']
        # Los pisos se marcarán como desconectados hasta que se reconecten
        for num, floor_data in state.get('floors', {}).items():
            num = int(num)
            self.floors[num] = Floor(
                number=num,
                name=floor_data['name'],
                sid='',
                connected=False,
                last_seen=datetime.fromisoformat(floor_data.get('last_seen', datetime.now().isoformat()))
            )
            self.name_to_floor[floor_data['name']] = num
    
    def get_saveable_state(self) -> dict:
        """Retorna el estado que debe persistirse."""
        return {
            'floors': {
                num: floor.to_dict()
                for num, floor in self.floors.items()
            },
            'name_to_floor': self.name_to_floor
        }
