def is_duplicate_serial(assets_list: list, serial_number: str) -> bool:
    for asset in assets_list:
        if asset["serial_number"].upper() == serial_number.upper():
            return True
    return False