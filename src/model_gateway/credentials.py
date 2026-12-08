"""Load process or Windows user environment credentials without logging values."""
import os

VARIABLE='DEEPSEEK_API_KEY'

def load_model_key():
    value=os.environ.get(VARIABLE,'')
    if not value and os.name=='nt':
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,'Environment') as key:
                candidate,kind=winreg.QueryValueEx(key,VARIABLE)
            if kind in (winreg.REG_SZ,winreg.REG_EXPAND_SZ) and isinstance(candidate,str):
                value=candidate
        except FileNotFoundError:
            value=''
    if not value:
        return None
    if len(value)<16 or not value.isascii() or any(ord(c)<=32 or ord(c)==127 for c in value):
        raise ValueError('MODEL_CREDENTIAL_FORMAT_INVALID')
    os.environ[VARIABLE]=value
    return value
