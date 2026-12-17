import ctypes
from copy import deepcopy
import pytest
from disktest.nand import decode_id,evaluate,sample_for,probe
from disktest.nand_transport import Reader,SgIo,validate_sg


@pytest.fixture(autouse=True)
def generic_catalog(monkeypatch):
    from disktest import nand
    rows={f'QA-{i:03}':dict(serial=f'QA-{i:03}',controller='MAP1202',manufacturer='Micron',nand_model='N48R',cell_type='QLC') for i in range(1,11)}
    rows['QA-007'].update(controller='SM2259XT3',manufacturer='SanDisk',nand_model='BiCS6')
    rows['QA-008'].update(controller='MAS1102B',manufacturer='SanDisk',nand_model='BiCS5',cell_type='TLC')
    lookup=lambda serial:deepcopy(rows.get(serial))
    monkeypatch.setattr(nand,'sample_for',lookup)
    monkeypatch.setitem(globals(),'sample_for',lookup)


def base(ids=(),complete=True):
    return {'banks':[dict(decode_id(x),bank=str(i)) for i,x in enumerate(ids)],'scan_complete':complete,'controller':None,'responses':[],'errors':[]}


@pytest.mark.parametrize('fid,cell,model',[
 ('2C D3 0C 32 EA 30','QLC','N48R'),('2C D3 08 32 E8 34','TLC','B68S'),
 ('45 48 AC 03 7A E6','QLC',None),('45 49 AA 03 F2 65','TLC',None),
 ('9B C4 28 49 30 00','TLC',None),('9B D5 58 8D 20 00','QLC',None)])
def test_real_id_decoding(fid,cell,model):
    d=decode_id(fid);assert d['cell_type']==cell and d['nand_model']==model


@pytest.mark.parametrize('fid',['00 00 00 00 00 00','FF FF FF FF FF FF','45 41 53 54 45 52','2C AA BB CC DD EE','98 00 00 00 00 00'])
def test_unknown_or_ascii_never_becomes_tlc(fid):
    assert decode_id(fid)['cell_type'] is None


@pytest.mark.parametrize('fid',['2C 12','garbage','2C:00:11:22:33:44:55:66:77'])
def test_invalid_flash_ids_refused(fid):
    with pytest.raises(ValueError):decode_id(fid)


def test_expectations_never_populate_observed_values():
    e=evaluate(base(),sample_for('QA-009'))
    assert e['cell_type'] is None and e['comparison']=='UNKNOWN' and e['controller'] is None
    assert e['expected']['cell_type']=='QLC'


def test_partial_mixed_unknown_and_mismatch_are_not_passes():
    expected=sample_for('QA-009')
    assert evaluate(base(['2CD30C32EA30']),expected)['comparison']=='MATCH'
    assert evaluate(base(['2CD30C32EA30'],False),expected)['comparison']=='PARTIAL'
    assert evaluate(base(['2CD30C32EA30','2CAABBCCDDEE']),expected)['comparison']=='UNKNOWN'
    mixed=evaluate(base(['2CD30C32EA30','2CD30832E834']),expected)
    assert mixed['comparison']=='MISMATCH' and mixed['cell_type']=='MIXED'


def test_family_does_not_confirm_exact_controller_revision():
    b=base(['45489803766C']);b['controller']='MAS1102'
    assert evaluate(b,sample_for('QA-008'))['controller_comparison']=='UNKNOWN'


def test_sg_transport_rejects_short_transfer_and_bad_sense():
    h=SgIo();h.resid=1
    with pytest.raises(OSError):validate_sg(h,b'')
    h.resid=0;h.status=2
    with pytest.raises(OSError):validate_sg(h,bytes(64))
    sense=bytearray(22);sense[0]=0x72;sense[7]=14;sense[8]=9;sense[9]=12;sense[21]=0x50
    validate_sg(h,sense)
    sense[21]=0x51
    with pytest.raises(OSError):validate_sg(h,sense)


class Device:
    fd=-1;laboratory=False
    def check_fd(self):pass
    def boundary(self):self.checked=True


def test_vendor_command_allowlist_rejects_firmware_and_normal_sector_commands():
    r=Reader(Device())
    for cmd in (0x20,0x30,0x92,0xf1,0xef):
        with pytest.raises(ValueError):r.ata(cmd,0,1,0,0,0)
    with pytest.raises(ValueError):r.ata(0xf0,0x55,1,0xaa,0x55,0,bytes(512))
    with pytest.raises(ValueError):r.nvme(0x80,0,0,0) # format
    with pytest.raises(ValueError):r.nvme(0xc1,0x80,0x1234ff,1,bytes(512))


def test_smi_never_reads_normal_lbas_and_marks_partial(monkeypatch):
    r=Reader(Device());monkeypatch.setattr(r,'require_native_sata',lambda:None);calls=[]
    data=bytearray(1024);data[4]=2;data[0x20:0x28]=bytes.fromhex('4548AC037AE60000')
    def ata(*args,**kwargs):calls.append(args);return bytes(data)
    monkeypatch.setattr(r,'ata',ata);b=base();b['scan_complete']=False;r.smi_sata(b)
    assert [x[0] for x in calls]==[0xf0,0xf0]
    assert len(b['banks'])==1 and b['banks'][0]['cell_type']=='QLC' and not b['scan_complete']
    assert b['controller'] is None


def test_mas_requires_real_response_signature_and_preserves_bank_ids(monkeypatch):
    r=Reader(Device());monkeypatch.setattr(r,'require_native_sata',lambda:None)
    header=bytearray(4096);header[:8]=b',MA1102!';header[0x474:0x494]=bytes([255])*32;header[0x474]=0
    def ata(cmd,feature,*args,**kwargs):
        if cmd==0x86 and feature==0x86:return bytes(header)
        return bytes.fromhex('45489803766C00')+bytes(505)
    monkeypatch.setattr(r,'ata',ata);b=base();r.maxio_sata(b)
    assert b['controller']=='MAS1102' and b['scan_complete'] and len(b['banks'])==1
    header[:8]=bytes(8)
    with pytest.raises(ValueError,match='imzası'):r.maxio_sata(base())


def test_probe_failure_preserves_partial_evidence(monkeypatch):
    from disktest import nand_transport
    d=Device();d.laboratory=False
    class Failed:
        def __init__(self,*args):pass
        def smi_smart(self,b):raise OSError('unsupported smart')
        def smi_sata(self,b):b['responses'].append({'hex':'abcd'});raise OSError('unsupported')
    monkeypatch.setattr(nand_transport,'Reader',Failed)
    result=probe(d,sample_for('QA-007'))
    assert result['comparison']=='UNKNOWN' and result['responses'] and d.checked


def test_catalog_has_ten_exact_serials_and_no_product_code_inference():
    assert sum(sample_for('QA-'+str(i).zfill(3)) is not None for i in range(1,11))==10
    assert sample_for('QA-007')['cell_type']=='QLC'
    assert sample_for('OTHER') is None


@pytest.mark.parametrize('comparison', [None, 'UNKNOWN', 'PARTIAL', 'MISMATCH'])
def test_nand_is_informational_and_never_blocks_healthy_test(comparison):
    from disktest.installation_policy import installation_decision
    from test_service_features import evidence
    s=evidence();s['target']['identity']['serial']='QA-009'
    if comparison:s['nand']={'expected':sample_for('QA-009'),'comparison':comparison,'controller_comparison':'MISMATCH'}
    assert installation_decision(s)['eligible']


def test_maxio_64_slot_scan_and_partial_error(monkeypatch):
    for fail in (False,True):
        r=Reader(Device());monkeypatch.setattr(r,'require_map1202',lambda:None);selected=[0,0]
        def nvme(op,a,b,c,payload=None,size=512):
            if op==0xc1:
                if payload[2]==0x36:selected[:]=payload[3:5]
                return bytes(512)
            if size==4096:return b',MAP1202!'+bytes(4087)
            if selected==[0,1] and fail:raise OSError('unsupported slot')
            return bytes.fromhex('2CD30C32EA300000')+bytes(504) if selected==[0,0] else bytes(512)
        monkeypatch.setattr(r,'nvme',nvme);b=base();b['scan_complete']=False;r.maxio_nvme(b)
        assert len(b['banks'])==1 and b['queried_slots']==64
        assert b['scan_complete'] is (not fail)


def test_report_includes_expected_observed_and_partial_warning(tmp_path):
    from disktest.report import write_report,verify_manifest
    from test_service_features import evidence
    s=evidence();s['nand']=evaluate(base(['2CD30C32EA30'],False),sample_for('QA-009'))
    folder=write_report(s,tmp_path,with_pdf=False);html=next(folder.glob('*.html')).read_text(encoding='utf-8')
    assert 'NAND kimlikleri / TLC–QLC' in html and 'kapsam kısmi' in html and 'N48R' in html
    assert verify_manifest(folder)==[]
