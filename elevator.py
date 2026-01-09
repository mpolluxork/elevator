# -*- coding: utf-8 -*-
"""
Sistema de Elevadores Distribuido - Lógica de Elevadores
"""

from enum import Enum
from typing import List, Optional, Set
from dataclasses import dataclass, field
import config


class Direction(Enum):
    UP = 'subiendo'
    DOWN = 'bajando'
    IDLE = 'detenido'


class DoorState(Enum):
    OPEN = 'abierta'
    CLOSED = 'cerrada'
    OPENING = 'abriendo'
    CLOSING = 'cerrando'


@dataclass
class Elevator:
    """Representa un elevador individual."""
    name: str
    current_floor: int = 0
    direction: Direction = field(default=Direction.IDLE)
    door_state: DoorState = field(default=DoorState.CLOSED)
    destinations: List[int] = field(default_factory=list)
    passengers: Set[str] = field(default_factory=set)
    door_timer: int = 0  # Contador para tiempo de puertas abiertas
    
    def add_destination(self, floor: int) -> bool:
        """Agrega un destino a la cola si no está ya presente."""
        if floor not in self.destinations:
            self.destinations.append(floor)
            return True
        return False
    
    def remove_destination(self, floor: int) -> bool:
        """Remueve un destino de la cola."""
        if floor in self.destinations:
            self.destinations.remove(floor)
            return True
        return False
    
    def get_next_destination(self) -> Optional[int]:
        """Retorna el siguiente destino en la cola."""
        if self.destinations:
            return self.destinations[0]
        return None
    
    def add_passenger(self, user_name: str):
        """Agrega un pasajero al elevador."""
        self.passengers.add(user_name)
    
    def remove_passenger(self, user_name: str):
        """Remueve un pasajero del elevador."""
        self.passengers.discard(user_name)
    
    def to_dict(self) -> dict:
        """Convierte el estado del elevador a diccionario."""
        return {
            'name': self.name,
            'current_floor': self.current_floor,
            'direction': self.direction.value,
            'door_state': self.door_state.value,
            'destinations': self.destinations.copy(),
            'passengers': list(self.passengers),
            'door_timer': self.door_timer
        }


class ElevatorManager:
    """Gestiona todos los elevadores del sistema."""
    
    def __init__(self):
        self.elevators: dict[str, Elevator] = {}
        self._initialize_elevators()
    
    def _initialize_elevators(self):
        """Inicializa los elevadores según configuración."""
        for name in config.ELEVATOR_NAMES:
            self.elevators[name] = Elevator(name=name)
    
    def get_elevator(self, name: str) -> Optional[Elevator]:
        """Obtiene un elevador por nombre."""
        return self.elevators.get(name)
    
    def assign_elevator(self, origin_floor: int, available_floors: Set[int] = None) -> Optional[str]:
        """
        Asigna el elevador más cercano al piso de origen.
        Retorna el nombre del elevador asignado.
        """
        if available_floors is None:
            available_floors = set()
        
        best_elevator = None
        min_distance = float('inf')
        
        for name, elevator in self.elevators.items():
            distance = abs(elevator.current_floor - origin_floor)
            
            # Priorizar elevadores detenidos o que ya van en esa dirección
            if elevator.direction == Direction.IDLE:
                distance -= 0.5  # Pequeña ventaja para elevadores detenidos
            
            if distance < min_distance:
                min_distance = distance
                best_elevator = name
        
        return best_elevator
    
    def process_tick(self, available_floors: Set[int] = None) -> List[dict]:
        """
        Procesa un tick del sistema. Mueve los elevadores un paso.
        Retorna lista de eventos ocurridos (llegadas, aperturas, etc.)
        """
        if available_floors is None:
            available_floors = set(range(100))  # Si no se especifica, todos disponibles
        
        events = []
        
        for name, elevator in self.elevators.items():
            event = self._process_elevator_tick(elevator, available_floors)
            if event:
                events.append(event)
        
        return events
    
    def _process_elevator_tick(self, elevator: Elevator, available_floors: Set[int]) -> Optional[dict]:
        """Procesa un tick para un elevador individual."""
        
        # Si las puertas están abiertas, manejar el temporizador
        if elevator.door_state == DoorState.OPEN:
            elevator.door_timer -= 1
            if elevator.door_timer <= 0:
                elevator.door_state = DoorState.CLOSED
                return {
                    'type': 'doors_closed',
                    'elevator': elevator.name,
                    'floor': elevator.current_floor
                }
            return None
        
        # Si está abriendo o cerrando puertas, esperar
        if elevator.door_state in (DoorState.OPENING, DoorState.CLOSING):
            return None
        
        # Obtener el siguiente destino
        next_dest = elevator.get_next_destination()
        
        if next_dest is None:
            # Sin destinos, quedarse detenido
            elevator.direction = Direction.IDLE
            return None
        
        # Verificar que el destino esté disponible
        if next_dest not in available_floors:
            # Remover destino no disponible
            elevator.remove_destination(next_dest)
            return {
                'type': 'destination_removed',
                'elevator': elevator.name,
                'floor': next_dest,
                'reason': 'floor_unavailable'
            }
        
        # Mover hacia el destino
        if elevator.current_floor < next_dest:
            elevator.current_floor += 1
            elevator.direction = Direction.UP
        elif elevator.current_floor > next_dest:
            elevator.current_floor -= 1
            elevator.direction = Direction.DOWN
        
        # Verificar si llegamos al destino
        if elevator.current_floor == next_dest:
            elevator.direction = Direction.IDLE
            elevator.door_state = DoorState.OPEN
            elevator.door_timer = config.DOOR_OPEN_TIME
            elevator.remove_destination(next_dest)
            
            return {
                'type': 'arrived',
                'elevator': elevator.name,
                'floor': elevator.current_floor,
                'passengers': list(elevator.passengers)
            }
        
        return {
            'type': 'moving',
            'elevator': elevator.name,
            'floor': elevator.current_floor,
            'direction': elevator.direction.value
        }
    
    def get_state(self) -> dict:
        """Retorna el estado de todos los elevadores."""
        return {
            name: elevator.to_dict() 
            for name, elevator in self.elevators.items()
        }
    
    def load_state(self, state: dict):
        """Carga el estado de los elevadores desde un diccionario."""
        for name, data in state.items():
            if name in self.elevators:
                elevator = self.elevators[name]
                elevator.current_floor = data.get('current_floor', 0)
                elevator.direction = Direction(data.get('direction', 'detenido'))
                elevator.door_state = DoorState(data.get('door_state', 'cerrada'))
                elevator.destinations = data.get('destinations', [])
                elevator.passengers = set(data.get('passengers', []))
                elevator.door_timer = data.get('door_timer', 0)
