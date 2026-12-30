"""Small, verified patches to init.axf (8369HD, APP 20250320).

Each patch checks the original bytes first, so it refuses to touch another firmware version.
  door_popup: a door / boot / seat-belt change no longer opens the full-screen "Vehicle information"
              app (CarComputer); climabar.mod shows the car card / belt icon instead.
              0xe91e2432  jal 0xe915fc82 (EnterApp "CarComputer")  ->  nop
  bt_music_first: opening Bluetooth without a page (from Home) starts on BT Music instead of Dial.
              0xe9152404  c.li s0,1 (page 1 = Dial)  ->  c.j 0xe9152506 (s0 = 201 = BT Music)
  belt_binding: the status bar's seat-belt control ("ViewShowImageDashSeatBelt", added to SystemBar.data etc. by
              tools/add_belt_control.py) works on every screen. Each app binds control names to handlers through
              its own (name, handler) table; only one table has the belt entry (handler 0xe9168fe4: shows the
              symbol while the int at 0xe931e874 is non-zero; climabar.mod sets it from the belt bits). In every
              other table that binds the Bluetooth symbol, one entry no screen uses is pointed at the belt name +
              handler instead.
  (aa_stay, removed: kept the unit from jumping into Android Auto when a session started; that also bypassed the
              stock start of a wireless session (type 900: flag 0xe931df90 -> main loop opens the screen and closes the
              connect screen) and Android Auto had no sound. Not needed since no_startup_link: a session starts only
              from the Auto button, where its screen is wanted.)
  no_startup_link: a wireless link (Android Auto, CarPlay) the phone offers is opened only while its screen is shown
              (the Auto button). The connect handler 0xe91a89e6 opens it at once when the link's screen is shown
              (+116, set by lib_link_show) or bStartUpReconnectLink is on; otherwise it skips it only in the first
              50 s after power-on. Now bStartUpReconnectLink defaults to 0 (the key is not in Config.ini) and the
              50 s limit is gone, so an offer outside the Auto screen is always skipped.
              Without this, wireless Android Auto started by itself and took the phone's media from BT.
              0xe91b68f0  c.li a2,1 (default of bStartUpReconnectLink)  ->  c.li a2,0
              0xe91a8a70  bltu a5,a0,0xe91a8a80 (more than 50 s since power-on: open it)  ->  nop
  preset_names: the radio preset buttons show the learned RDS station name: the handlers of their two text
              controls (ViewShowStrSubFreq<i> and ViewShowStrSubFreq<i>Num, i = 1..6) in the radio screen's
              (name, handler) table point to the hooks at 0xe9000000 + 8 * i in climabar.mod (climabar_hooks in
              src/start.S), which call the stock handler and replace its text with the name when one is known.
  out_temp_binding: the status bar's outside-temperature control ("ViewShowStrOutTemperature", added to
              SystemBar.data, Main.data and BtMusic.data by tools/add_belt_control.py) works on every screen.
              In each app's string handler table, one unused date/time entry is pointed at "ViewShowStrOutTemperature"
              + the hook at 0xe9000030 in climabar.mod (outside_temp_text: blank until CAN vehicle data arrives,
              then e.g. "21.5°C").
  home_tile_media: Home's Radio and BT tiles switch natively between idle (big ring + "Radio" / "BT") and active
              (small ring + live RDS station / frequency or BT song title / artist) on the real frosted-glass cards:
              two unused image entries and six unused string entries in Main's handler tables point to climabar_hooks
              entries 7..14 (0xe9000038..0xe9000070).
  radio_name: the Radio screen's big main title (ViewShowStrMainFreqNum in Radio's string table, 0xe9277be8) points
              to climabar_hooks entry 15 (0xe9000078 -> radio_name_text), rendering live RDS PS (or frequency) using
              RadioRds.data's native ASCII image-font directly on layer 0 with zero overlay lag on screen switch.
  can_poll_always: the CAN task normally waits until the Home screen ("Main") has been visited at least once before
              latching bit 0 of 0xe932b260 (which gates 0xe91e4bba, the Raise CAN 2e 90 02 41 02 2a request for
              outside temperature and trip computer data). When the unit boots straight into Radio or BT Music,
              outside temperature stayed blank until Home was pressed. Dropping the "Main" check lets polling start
              immediately after the CAN handshake on any screen.
              0xe91e3532  c.bnez a0,0xe91e3548  ->  c.nop
  climate_no_popup: a climate change no longer opens the full-screen AirCondition app (climabar.mod shows its strip);
              the full climate page still opens from its button and refreshes. The climate decoder (0xe91e2566) opens
              the app unless the climate UI block's +4 is set (then it only marks a refresh): the check is gone.
              0xe91e2568  c.beqz a4,0xe91e2576  ->  c.nop

usage: patch_initaxf.py <init.axf> <out init.axf> [patch ...]   (default: all)
"""
import sys

BASE, FILE_OFF = 0xe9100000, 0x16c        # init.axf LOAD segment: vaddr 0xe9100000 at file offset 0x16c
NOP = bytes.fromhex('13000000')
BELT_ENTRY = (0xe9272a78).to_bytes(8, 'little') + (0xe9168fe4).to_bytes(8, 'little')   # "ViewShowImageDashSeatBelt"
OUT_TEMP_ENTRY = (0xe926aa70).to_bytes(8, 'little') + (0xe9000030).to_bytes(8, 'little')   # "ViewShowStrOutTemperature" -> outside_temp_text


PATCHES = {
    'door_popup': (0xe91e2432, bytes.fromhex('ef d0 17 85'), NOP),
    'no_startup_link': [
        (0xe91b68f0, bytes.fromhex('0546'), bytes.fromhex('0146')),
        (0xe91a8a70, bytes.fromhex('63e8a700'), NOP),
    ],
    'climate_no_popup': (0xe91e2568, bytes.fromhex('19c7'), bytes.fromhex('0100')),
    'bt_music_first': (0xe9152404, bytes.fromhex('05 44'), bytes.fromhex('09 a2')),
    'preset_names': [(table + 16 * k + 8, (h).to_bytes(8, 'little'), (0xe9000000 + 8 * k).to_bytes(8, 'little'))
                     for table, handlers in (
                         (0xe9277c18, (0xe9177202, 0xe91771f6, 0xe91771ea, 0xe91771de, 0xe91771d2, 0xe91771c6)),  # ViewShowStrSubFreq<i>
                         (0xe9277c78, (0xe917713e, 0xe9177132, 0xe9177126, 0xe917711a, 0xe917710e, 0xe9177102)),  # ...<i>Num (no unit)
                     ) for k, h in enumerate(handlers)],
    'belt_binding': [(va, bytes.fromhex(old), BELT_ENTRY) for va, old in (
        (0xe9266b68, '487126e900000000801415e900000000'),   # Bt:  ViewShowImageBtConnectWireless
        (0xe926d358, '387226e900000000a0bf15e900000000'),   # ViewShowImageBtConnect2
        (0xe9274f58, 'f85827e900000000c21117e900000000'),   # ViewShowImagePlayMode2
        (0xe9277220, '387226e9000000008c3117e900000000'),   # ViewShowImageBtConnect2
        (0xe9277998, '508227e9000000004e5417e900000000'),   # Radio: ViewShowImageStEx
        (0xe9278e18, '387226e900000000ec7b17e900000000'),   # ViewShowImageBtConnect2
        (0xe927ae70, '18cc27e9000000001ea617e900000000'),   # ViewShowImageColorLamp
        (0xe9288a70, '409128e900000000aa5418e900000000'),   # ViewShowImageBtConnect3
        (0xe9289af8, '387226e9000000009e7218e900000000'),   # ViewShowImageBtConnect2
    )],
    'out_temp_binding': [(va, bytes.fromhex(old), OUT_TEMP_ENTRY) for va, old in (
        (0xe9266f58, 'a88626e9000000003e1615e900000000'),   # Bt:        ViewShowStrMD2
        (0xe926d458, 'a88626e90000000062c715e900000000'),   # Link:      ViewShowStrMD2
        (0xe92714e8, 'e83a27e9000000008e5716e900000000'),   # Main:      ViewShowStrYMD2
        (0xe9275598, 'e83a27e900000000ecb316e900000000'),   # Player:    ViewShowStrYMD2
        (0xe92772f0, 'e83a27e9000000007a3417e900000000'),   #            ViewShowStrYMD2
        (0xe9277f88, 'a88626e900000000d65a17e900000000'),   # Radio:     ViewShowStrMD2
        (0xe9278ee8, 'e83a27e900000000ca7d17e900000000'),   #            ViewShowStrYMD2
        (0xe927bcc0, 'b03a27e900000000eaaa17e900000000'),   # Setup:     ViewShowStrHour
        (0xe9288cf0, 'e83a27e900000000be5e18e900000000'),   # SystemBar: ViewShowStrYMD2
        (0xe9289e18, 'e83a27e900000000947f18e900000000'),   # Video:     ViewShowStrYMD2
    )],
    'home_tile_media': [
        # Main image table: replace only handler pointers of two unused entries (names stay as-is)
        (0xe9270a58 + 8, bytes.fromhex('105116e900000000'), (0xe9000038).to_bytes(8, 'little')),  # ViewShowImageBtConnect2 -> Radio ring
        (0xe9270a68 + 8, bytes.fromhex('985016e900000000'), (0xe9000040).to_bytes(8, 'little')),  # ViewShowImageDayNight   -> BT ring
        # Main string table: replace only handler pointers of six unused date/time entries
        (0xe9271478 + 8, bytes.fromhex('f26816e900000000'), (0xe9000048).to_bytes(8, 'little')),  # ViewShowStrHour   -> Radio idle
        (0xe9271488 + 8, bytes.fromhex('b46816e900000000'), (0xe9000050).to_bytes(8, 'little')),  # ViewShowStrMinute -> Radio title
        (0xe9271498 + 8, bytes.fromhex('226816e900000000'), (0xe9000058).to_bytes(8, 'little')),  # ViewShowStrWeek   -> Radio sub
        (0xe92714f8 + 8, bytes.fromhex('365716e900000000'), (0xe9000060).to_bytes(8, 'little')),  # ViewShowStrYMD4   -> BT idle
        (0xe9271508 + 8, bytes.fromhex('7e5e16e900000000'), (0xe9000068).to_bytes(8, 'little')),  # ViewShowStrMD     -> BT title
        (0xe9271518 + 8, bytes.fromhex('c26416e900000000'), (0xe9000070).to_bytes(8, 'little')),  # ViewShowStrMD2    -> BT sub
    ],
    'radio_name': (0xe9277be8 + 8, bytes.fromhex('026e17e900000000'), (0xe9000078).to_bytes(8, 'little')),  # Radio: ViewShowStrMainFreqNum -> radio_name_text
    'can_poll_always': (0xe91e3532, bytes.fromhex('19e9'), bytes.fromhex('0100')),
}


def main(src, out, names):
    data = bytearray(open(src, 'rb').read())
    for name in names or PATCHES:
        p = PATCHES[name]
        for va, old, new in p if isinstance(p, list) else [p]:
            o = va - BASE + FILE_OFF
            cur = bytes(data[o:o + len(old)])
            if cur == new:
                print(f'{name}: 0x{va:x} already applied')
                continue
            if cur != old:
                sys.exit(f'{name}: unexpected bytes at 0x{va:x}: {cur.hex()} (expected {old.hex()}) - other firmware?')
            data[o:o + len(new)] = new
            print(f'{name}: 0x{va:x} {old.hex()} -> {new.hex()}')
    open(out, 'wb').write(data)


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2], sys.argv[3:])
