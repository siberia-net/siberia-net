from kardon.core.schemas import Command
from research.swarm.mavlink_bridge import (
    MAV_CMD_NAV_LAND,
    MAV_CMD_NAV_RETURN_TO_LAUNCH,
    MAV_CMD_NAV_WAYPOINT,
    MavlinkBridge,
)

ZONE = [
    (57.10, 83.60),
    (57.14, 83.60),
    (57.14, 83.66),
    (57.10, 83.66),
]


class StubAuth:
    def verify(self, cmd: Command) -> bool:
        return cmd.signature == 'valid'


def test_send_command_and_replay_protection():
    bridge = MavlinkBridge(dry_run=True, auth=StubAuth(), geofence=ZONE)
    assert bridge.connect() is True

    cmd = Command('UNIT-01', 1, 57.12, 83.63, 'valid')
    packet = bridge.send_command(cmd, altitude=65.0)
    assert packet is not None
    assert packet['msg_type'] == 'SET_POSITION_TARGET_GLOBAL_INT'
    assert packet['lat_int'] == 571200000
    assert packet['lon_int'] == 836300000
    assert packet['alt'] == 65.0

    replay = bridge.send_command(Command('UNIT-01', 1, 57.12, 83.63, 'valid'))
    assert replay is None
    assert bridge.rejected[-1]['reason'] == 'replay_tick'


def test_zero_trust_rejects_bad_signature_and_geofence_with_rtl():
    bridge = MavlinkBridge(
        dry_run=True,
        auth=StubAuth(),
        geofence=ZONE,
        auto_rtl_on_reject=True,
    )

    bad_sig = bridge.send_command(Command('UNIT-01', 1, 57.12, 83.63, 'forged'))
    assert bad_sig is None
    assert bridge.rejected[-1]['reason'] == 'invalid_signature'
    assert bridge.sent_packets[-1]['command'] == MAV_CMD_NAV_RETURN_TO_LAUNCH

    outside = bridge.send_command(Command('UNIT-02', 1, 60.00, 83.63, 'valid'))
    assert outside is None
    assert bridge.rejected[-1]['reason'] == 'outside_geofence'
    assert bridge.sent_packets[-1]['command'] == MAV_CMD_NAV_RETURN_TO_LAUNCH


def test_mission_land_and_telemetry_parsing():
    bridge = MavlinkBridge(dry_run=True, auth=StubAuth(), geofence=ZONE)
    cmds = [
        Command('UNIT-01', 1, 57.11, 83.61, 'valid'),
        Command('UNIT-01', 2, 57.99, 83.99, 'valid'),
        Command('UNIT-01', 3, 57.13, 83.65, 'valid'),
    ]
    items = bridge.send_mission(cmds, altitude=80.0)
    assert len(items) == 2
    assert [i['seq'] for i in items] == [0, 1]
    assert items[0]['command'] == MAV_CMD_NAV_WAYPOINT
    assert len(bridge.rejected) == 1

    land = bridge.send_land('UNIT-01')
    assert land['command'] == MAV_CMD_NAV_LAND

    state = bridge.parse_telemetry(
        drone_id='UNIT-01',
        tick=4,
        global_pos={'lat': 571250000, 'lon': 836400000},
        sys_status={'battery_remaining': 78},
    )
    assert state.x == 57.125
    assert state.y == 83.64
    assert state.battery == 78.0
    assert state.status == 'active'