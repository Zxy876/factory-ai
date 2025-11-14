import requests

def upload(file_path, url):
    print("⬆ 上传中:", file_path)
    files = {"file": open(file_path, "rb")}
    r = requests.post(url, files=files)
    print("服务器响应:", r.status_code)
    return r.status_code == 200
