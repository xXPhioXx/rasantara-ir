from pathlib import Path
import argparse, gdown

DATA = Path(__file__).resolve().parent / 'data'
IDS = {'korpus': '1pRXCD3jc_uZAH3MCC_k1HzjnfOkvrMlQ',
       'kamus': '1soS_72T6kgwGfUo68IbqYAK6EG3Pue8E'}

def download(nama, force=False):
    DATA.mkdir(exist_ok=True)
    target = DATA / f'{nama}.csv'
    if force or not target.exists():
        gdown.download(id=IDS[nama],output=str(target),quiet=False)
    if not target.exists() or target.stat().st_size==0:
        raise RuntimeError(f'Data {nama} tidak tersedia. Simpan secara manual sebagai {target}')
    return target

if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--force',action='store_true')
    args=parser.parse_args()
    for name in IDS: print(download(name,args.force))
