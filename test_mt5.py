import MetaTrader5 as mt5
from dotenv import load_dotenv
import os

load_dotenv()

login    = int(os.getenv("MT5_LOGIN"))
password = os.getenv("MT5_PASSWORD")
server   = os.getenv("MT5_SERVER")

print(f"Login:  {login}")
print(f"Server: {server}")
print(f"MT5 version: {mt5.__version__}")

# Try init without params first
print("\nTrying init without params...")
if mt5.initialize():
    print("SUCCESS — connected without params")
    info = mt5.account_info()
    print(f"Account: {info.login if info else 'unknown'}")
    mt5.shutdown()
else:
    print(f"Failed: {mt5.last_error()}")

# Try with just server
print("\nTrying with login+password+server...")
if mt5.initialize(login=login, password=password, server=server):
    print("SUCCESS")
    mt5.shutdown()
else:
    print(f"Failed: {mt5.last_error()}")

# Try finding terminal path
import glob
paths = glob.glob("C:\\Program Files\\*\\terminal64.exe") + \
        glob.glob("C:\\Program Files (x86)\\*\\terminal64.exe") + \
        glob.glob(f"C:\\Users\\{os.getenv('USERNAME')}\\AppData\\Roaming\\MetaQuotes\\Terminal\\*\\terminal64.exe")
print(f"\nFound MT5 terminals: {paths}")
