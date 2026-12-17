"""NAND evidence: device Flash ID decoding is never populated from expectations."""
import json
from pathlib import Path
import re

SOURCES = {
 'reader': 'https://github.com/pseudolabel/ssd-flash-id/tree/6f2669eda74ad414669a57f16023a84b6c170ff2',
 'cell_bits': 'https://www.kioxia.com/content/dam/kioxia/newidr/productinfo/datasheet/202502/DST_TC58BVG0S3HTAI0-TDE_EN_31469.pdf',
 'smi': 'https://github.com/privatecoder/ts4tssd230s-firmware-toolkit/blob/main/TS-SSD230S-Firmware-Update.md',
}
MFR = {0x2c:'Micron',0x45:'SanDisk',0x98:'Kioxia/Toshiba',0x9b:'YMTC',0x89:'Intel',0xb5:'SpecTek',0xad:'SK Hynix',0xec:'Samsung'}
# Full six-byte matches only, adapted from the MIT upstream NAND table.
MICRON = {}
for model,cell,patterns in [
 ('N48R','QLC',['D30C32EA30','E38D32EA30','F38E32EA30']),
 ('B68S','TLC',['D30832E834','E38932E834','F38A32E834','D30832E835','E38932E835','F38A32E835']),
 ('B47R','TLC',['C30832EA30','D38932EA30','E38A32EA30']),
 ('B58R','TLC',['D30832E830','E38932E830','F38A32E830','D30832E831','E38932E831','F38A32E831']),
 ('N58R','QLC',['D30C42EE30','E38D42EE30','F38E42EE30','D30C42EE31','E38D42EE31','F38E42EE31'])]:
 for pattern in patterns:MICRON[bytes.fromhex('2C'+pattern)] = (model,cell)


def sample_for(serial):
    path=Path(__file__).parent/'data/samples-20261127.json'
    return json.loads(path.read_text(encoding='utf-8')).get(serial) if path.is_file() else None


def decode_id(value):
    if isinstance(value,str):
        tokens=re.findall(r'(?:0x)?([0-9a-fA-F]{2})',value)
        residue=re.sub(r'(?:0x)?[0-9a-fA-F]{2}|[\s,:;-]','',value)
        if residue:raise ValueError('Flash ID yalnız 6–8 onaltılık bayt içermeli.')
        value=bytes(int(t,16) for t in tokens)
    if not isinstance(value,bytes) or not 6<=len(value)<=8:raise ValueError('Flash ID 6–8 bayt olmalı.')
    result={'flash_id':value.hex(' ').upper(),'manufacturer':MFR.get(value[0]),'cell_type':None,'nand_model':None,'decoding':'unknown','source':SOURCES['reader']}
    if len(set(value))==1 or not result['manufacturer']:return result
    if value[:6] in MICRON:
        result['nand_model'],result['cell_type']=MICRON[value[:6]];result['decoding']='full-six-byte-database-match'
    elif value[0] in (0x45,0x98) and value[2]&0xf0 in (0x90,0xa0) and value[3]==3 and value[4] in (0x72,0x76,0x7a,0x7e,0xf2,0xf6,0xfa,0xfe):
        # Cell type field only. BiCS generation is NOT inferred from a name, speed or ambiguous generation byte.
        result['cell_type']=('SLC','MLC','TLC','QLC')[(value[2]>>2)&3];result['decoding']='vendor-id-cell-field'
    elif value[:6]==bytes.fromhex('9BD5588D2000'):
        result['cell_type']='QLC';result['decoding']='known-ymtc-id-exception'
    elif value[0]==0x9b and value[1:5] in tuple(bytes.fromhex(x) for x in ('C3482510','C4284920','C5294920','C4284930','C5294930','C5587130','C6597130','C55C5530')):
        result['cell_type']=('SLC','MLC','TLC','QLC')[(value[2]>>2)&3];result['decoding']='vendor-id-cell-field'
    return result


def evaluate(evidence, expected=None):
    evidence=dict(evidence);evidence['expected']=expected
    banks=evidence.get('banks',[])
    known=[b.get('cell_type') for b in banks if b.get('cell_type')]
    all_known=bool(banks) and len(known)==len(banks)
    types=set(known)
    evidence['cell_type']=next(iter(types)) if len(types)==1 else 'MIXED' if len(types)>1 else None
    evidence['confidence']='experimental-vendor-response' if banks else 'not-detected'
    evidence['physical_validation']=False
    if expected:
        if any(t!=expected['cell_type'] for t in known):state='MISMATCH'
        elif not all_known:state='UNKNOWN'
        elif not evidence.get('scan_complete'):state='PARTIAL'
        else:state='MATCH'
        evidence['comparison']=state
        actual=evidence.get('controller')
        # MAS1102 family != proof of the B revision; SMI routing hints are not observed controllers.
        evidence['controller_comparison']='MATCH' if actual==expected['controller'] else 'UNKNOWN' if not actual or (actual=='MAS1102' and expected['controller']=='MAS1102B') else 'MISMATCH'
        manufacturers={b.get('manufacturer') for b in banks if b.get('manufacturer')}
        evidence['manufacturer_comparison']='MISMATCH' if any(m!=expected['manufacturer'] for m in manufacturers) else 'MATCH' if all_known and len(manufacturers)==1 else 'UNKNOWN'
        models={b.get('nand_model') for b in banks if b.get('nand_model')}
        evidence['model_comparison']='MISMATCH' if any(m!=expected['nand_model'] for m in models) else 'MATCH' if bool(banks) and all(b.get('nand_model') for b in banks) else 'UNKNOWN'
    else:evidence['comparison']='NOT-LISTED'
    evidence['notice']='Deneysel yazılımsal tespit. Yalnız yanıt alınan NAND kimliklerini kapsar; tedarikçi beyanı ölçüm değildir. Numunelerde fiziksel kabul henüz yapılmadı.'
    return evidence


def probe(device, expected=None, budget_seconds=20):
    if expected is None:expected=sample_for(device.authorization.target.serial)
    base={'schema_version':1,'banks':[],'scan_complete':False,'controller':None,'sources':SOURCES,'responses':[],'errors':[]}
    if device.laboratory or not expected:
        base['errors'].append('Numune listesinde olmayan/laboratuvar aygıtında özel NAND komutu çalıştırılmadı.')
        return evaluate(base,expected)
    try:
        from .nand_transport import Reader
        reader=Reader(device,budget_seconds)
        ctrl=expected['controller']
        if ctrl=='MAP1202':reader.maxio_nvme(base)
        elif ctrl=='MAS1102B':reader.maxio_sata(base)
        elif ctrl in ('SM2259XT2','SM2259XT3'):
            try:
                reader.smi_smart(base)
            except (ValueError,OSError) as exc:
                base['errors'].append('SMART Flash ID • '+str(exc))
                if not getattr(device,'read_only',False):
                    reader.smi_sata(base)
    except (OSError,ValueError,RuntimeError,TimeoutError) as exc:
        base['errors'].append(base.get('method','NAND')+' • '+str(exc))
    finally:device.boundary()
    return evaluate(base,expected)
