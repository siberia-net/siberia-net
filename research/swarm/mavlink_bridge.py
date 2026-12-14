from __future__ import annotations

from shapely.geometry import Point, Polygon

from kardon.core.schemas import Command, DroneState

MAV_FRAME_GLOBAL_RELATIVE_ALT_INT = 6
MAV_CMD_NAV_WAYPOINT = 16
MAV_CMD_NAV_RETURN_TO_LAUNCH = 20
MAV_CMD_NAV_LAND = 21
POSITION_ONLY_MASK = 0x0DF8


class MavlinkBridge:
    def __init__(
        self,
        connection_str: str = 'udp:127.0.0.1:14550',
        dry_run: bool = True,
        auth=None,
        geofence=None,
        default_altitude: float = 50.0,
        auto_rtl_on_reject: bool = False,
    ):
        self.connection_str = connection_str
        self.dry_run = dry_run
        self.auth = auth
        self.geofence = geofence
        self.default_altitude = float(default_altitude)
        self.auto_rtl_on_reject = auto_rtl_on_reject
        self._conn = None
        self.connected = False
        self._last_tick: dict[str, int] = {}
        self.sent_packets: list[dict] = []
        self.rejected: list[dict] = []

    def connect(self, timeout: float = 10.0) -> bool:
        if self.dry_run:
            self.connected = True
            return True
        from pymavlink import mavutil

        self._conn = mavutil.mavlink_connection(self.connection_str)
        self._conn.wait_heartbeat(timeout=timeout)
        self.connected = True
        return True

    def close(self) -> None:
        if self._conn is not None:
            self._conn.close()
            self._conn = None
        self.connected = False

    def _in_geofence(self, lat: float, lon: float) -> bool:
        if self.geofence is None:
            return True
        if hasattr(self.geofence, 'is_inside'):
            return bool(self.geofence.is_inside(lat, lon))
        if isinstance(self.geofence, Polygon):
            return bool(self.geofence.covers(Point(lat, lon)))
        if isinstance(self.geofence, (list, tuple)) and len(self.geofence) >= 3:
            return bool(Polygon(self.geofence).covers(Point(lat, lon)))
        if hasattr(self.geofence, 'contains'):
            try:
                return bool(self.geofence.contains(lat, lon))
            except TypeError:
                return bool(self.geofence.contains(Point(lat, lon)))
        return True

    def validate_command(self, cmd: Command) -> tuple[bool, str]:
        if not (-90.0 <= cmd.target_x <= 90.0 and -180.0 <= cmd.target_y <= 180.0):
            return False, 'invalid_coordinates'
        if cmd.tick <= self._last_tick.get(cmd.drone_id, -1):
            return False, 'replay_tick'
        if self.auth is not None and not self.auth.verify(cmd):
            return False, 'invalid_signature'
        if not self._in_geofence(cmd.target_x, cmd.target_y):
            return False, 'outside_geofence'
        return True, 'ok'

    def _reject(self, cmd: Command, reason: str) -> None:
        self.rejected.append(
            {
                'drone_id': cmd.drone_id,
                'tick': cmd.tick,
                'reason': reason,
            }
        )
        if self.auto_rtl_on_reject:
            self.send_rtl(cmd.drone_id)

    def encode_goto(self, cmd: Command, altitude: float | None = None) -> dict:
        alt = float(self.default_altitude if altitude is None else altitude)
        return {
            'msg_type': 'SET_POSITION_TARGET_GLOBAL_INT',
            'drone_id': cmd.drone_id,
            'tick': cmd.tick,
            'coordinate_frame': MAV_FRAME_GLOBAL_RELATIVE_ALT_INT,
            'type_mask': POSITION_ONLY_MASK,
            'lat_int': int(round(cmd.target_x * 1e7)),
            'lon_int': int(round(cmd.target_y * 1e7)),
            'alt': alt,
        }

    def encode_mission_item(
        self,
        seq: int,
        cmd: Command,
        altitude: float | None = None,
    ) -> dict:
        alt = float(self.default_altitude if altitude is None else altitude)
        return {
            'msg_type': 'MISSION_ITEM_INT',
            'seq': seq,
            'drone_id': cmd.drone_id,
            'tick': cmd.tick,
            'frame': MAV_FRAME_GLOBAL_RELATIVE_ALT_INT,
            'command': MAV_CMD_NAV_WAYPOINT,
            'x': int(round(cmd.target_x * 1e7)),
            'y': int(round(cmd.target_y * 1e7)),
            'z': alt,
        }

    def send_command(self, cmd: Command, altitude: float | None = None) -> dict | None:
        ok, reason = self.validate_command(cmd)
        if not ok:
            self._reject(cmd, reason)
            return None

        self._last_tick[cmd.drone_id] = cmd.tick
        packet = self.encode_goto(cmd, altitude=altitude)

        if not self.dry_run:
            if not self.connected:
                self.connect()
            self._conn.mav.set_position_target_global_int_send(
                0,
                self._conn.target_system,
                self._conn.target_component,
                packet['coordinate_frame'],
                packet['type_mask'],
                packet['lat_int'],
                packet['lon_int'],
                packet['alt'],
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
            )

        self.sent_packets.append(packet)
        return packet

    def send_mission(
        self,
        commands: list[Command],
        altitude: float | None = None,
    ) -> list[dict]:
        items: list[dict] = []
        for cmd in commands:
            ok, reason = self.validate_command(cmd)
            if not ok:
                self._reject(cmd, reason)
                continue
            self._last_tick[cmd.drone_id] = cmd.tick
            item = self.encode_mission_item(len(items), cmd, altitude=altitude)
            if not self.dry_run:
                if not self.connected:
                    self.connect()
                self._conn.mav.mission_item_int_send(
                    self._conn.target_system,
                    self._conn.target_component,
                    item['seq'],
                    item['frame'],
                    item['command'],
                    0,
                    1,
                    0.0,
                    0.0,
                    0.0,
                    0.0,
                    item['x'],
                    item['y'],
                    item['z'],
                )
            self.sent_packets.append(item)
            items.append(item)
        return items

    def _send_mav_cmd(self, drone_id: str, mav_cmd: int) -> dict:
        packet = {
            'msg_type': 'COMMAND_LONG',
            'drone_id': drone_id,
            'command': mav_cmd,
        }
        if not self.dry_run:
            if not self.connected:
                self.connect()
            self._conn.mav.command_long_send(
                self._conn.target_system,
                self._conn.target_component,
                mav_cmd,
                0,
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
            )
        self.sent_packets.append(packet)
        return packet

    def send_rtl(self, drone_id: str) -> dict:
        return self._send_mav_cmd(drone_id, MAV_CMD_NAV_RETURN_TO_LAUNCH)

    def send_land(self, drone_id: str) -> dict:
        return self._send_mav_cmd(drone_id, MAV_CMD_NAV_LAND)

    def parse_telemetry(
        self,
        drone_id: str,
        tick: int,
        global_pos: dict,
        sys_status: dict | None = None,
        status: str = 'active',
    ) -> DroneState:
        lat = round(float(global_pos['lat']) / 1e7, 7)
        lon = round(float(global_pos['lon']) / 1e7, 7)
        battery = float((sys_status or {}).get('battery_remaining', 100.0))
        battery = max(0.0, min(100.0, battery))
        return DroneState(
            drone_id=drone_id,
            tick=tick,
            x=lat,
            y=lon,
            battery=battery,
            status=status,
        )

    def read_telemetry(
        self,
        drone_id: str,
        tick: int,
        timeout: float = 2.0,
    ) -> DroneState | None:
        if self.dry_run or self._conn is None:
            return None
        pos = self._conn.recv_match(
            type='GLOBAL_POSITION_INT',
            blocking=True,
            timeout=timeout,
        )
        if pos is None:
            return None
        sys_msg = self._conn.recv_match(type='SYS_STATUS', blocking=False)
        return self.parse_telemetry(
            drone_id=drone_id,
            tick=tick,
            global_pos=pos.to_dict(),
            sys_status=sys_msg.to_dict() if sys_msg else None,
        )