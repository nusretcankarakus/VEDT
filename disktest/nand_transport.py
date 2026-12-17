"""Bounded vendor Flash-ID queries on the existing exclusively pinned fd.
No normal LBA reads, firmware downloads, ROM entry, erase or format commands.
Protocol constants adapted from MIT sources documented in docs/NAND-TESPITI.md.
"""
import ctypes
import os
from pathlib import Path
import re
import struct
import time
from .nand import decode_id


class SgIo(ctypes.Structure):
    _fields_=[('interface_id',ctypes.c_int),('dxfer_direction',ctypes.c_int),('cmd_len',ctypes.c_ubyte),
        ('mx_sb_len',ctypes.c_ubyte),('iovec_count',ctypes.c_ushort),('dxfer_len',ctypes.c_uint),
        ('dxferp',ctypes.c_void_p),('cmdp',ctypes.c_void_p),('sbp',ctypes.c_void_p),
        ('timeout',ctypes.c_uint),('flags',ctypes.c_uint),('pack_id',ctypes.c_int),('usr_ptr',ctypes.c_void_p),
        ('status',ctypes.c_ubyte),('masked_status',ctypes.c_ubyte),('msg_status',ctypes.c_ubyte),
        ('sb_len_wr',ctypes.c_ubyte),('host_status',ctypes.c_ushort),('driver_status',ctypes.c_ushort),
        ('resid',ctypes.c_int),('duration',ctypes.c_uint),('info',ctypes.c_uint)]


def validate_sg(header,sense):
    if header.host_status or header.driver_status & ~8 or header.resid:
        raise OSError('NAND SG_IO aktarımı eksik veya hatalı.')
    if header.status == 0:return
    if header.status != 2 or len(sense)<8 or (sense[0]&0x7f) not in (0x72,0x73) or (sense[1]&15) not in (0,1):
        raise OSError('NAND SCSI komutu reddedildi.')
    end=min(len(sense),8+sense[7]);pos=8
    while pos+2<=end:
        length=sense[pos+1]
        if pos+2+length>end:break
        if sense[pos]==9 and length>=12:
            if sense[pos+13]&0x21:raise OSError('NAND ATA aygıt hatası.')
            return
        pos+=2+length
    raise OSError('NAND ATA dönüş durumu doğrulanamadı.')


class Reader:
    def __init__(self,device,budget=20):
        self.device=device;self.deadline=time.monotonic()+min(30,max(1,budget))

    def timeout(self):
        left=self.deadline-time.monotonic()
        if left<=0:raise TimeoutError('NAND kimlik okuma süresi doldu; kapsam eksik.')
        self.device.check_fd()
        return max(1,min(1500,int(left*1000)))

    def ata(self,command,features,count,low,mid,high,payload=None,size=512):
        # An explicit allowlist: no other ATA commands can leave this module.
        approved={(0x20,0,1,0xaa,0,0):('in',512),(0x20,0,1,0xaa,0x55,0):('in',512),
                  (0xb0,0,1,0,0x4f,0xc2):('in',512),
                  (0xf0,0x55,1,0xaa,0x55,0):('out',512),
                  (0xf0,0x20,2,0,0,0):('in',1024),
                  (0x88,0x12,1,0xff,0,0):('out',512),
                  (0x86,0x86,8,0x12,0,0):('in',4096),
                  (0x88,0x12,0x34,0xff,0,0):('out',512),
                  (0x86,0x36,0x34,0x12,0,0):('in',512)}
        key=(command,features,count,low,mid,high)
        if key not in approved:raise ValueError('NAND ATA komutu izin listesinde değil.')
        direction,expected=approved[key]
        if getattr(self.device,'read_only',False) and direction=='out':
            raise ValueError('Salt okunur modda dışarı veri gönderen NAND isteği atlandı.')
        if size!=expected:raise ValueError('NAND ATA yanıt boyutu geçersiz.')
        if direction=='out':
            if not isinstance(payload,bytes) or len(payload)!=512:raise ValueError('NAND tanı isteği eksik.')
            allowed=bytearray(512)
            if command==0xf0:allowed[0:2]=bytes([0xf0,0x20])
            else:
                allowed[:3]=bytes([0xff,0xe5,0x86 if count==1 else 0x36])
                if count==1:allowed[3]=3
                else:
                    if payload[7]>7 or payload[0x1c]>>3!=payload[7]:raise ValueError('NAND kanal isteği geçersiz.')
                    allowed[7]=payload[7];allowed[0x1c]=payload[0x1c]
            if payload!=bytes(allowed):raise ValueError('NAND tanı yükü izin listesine uymuyor.')
        timeout=self.timeout();import fcntl
        cdb=bytes([0x85,(5 if direction=='out' else 4)<<1,0x26 if direction=='out' else 0x2e,0,features,0,count,0,low,0,mid,0,high,0x40 if command==0xb0 else 0xe0,command,0])
        cb=ctypes.create_string_buffer(cdb);sense=ctypes.create_string_buffer(64)
        buf=ctypes.create_string_buffer(payload or bytes(size),size)
        hdr=SgIo();hdr.interface_id=ord('S');hdr.dxfer_direction=-2 if direction=='out' else -3
        hdr.cmd_len=16;hdr.mx_sb_len=64;hdr.dxfer_len=size;hdr.dxferp=ctypes.addressof(buf)
        hdr.cmdp=ctypes.addressof(cb);hdr.sbp=ctypes.addressof(sense);hdr.timeout=timeout
        fcntl.ioctl(self.device.fd,0x2285,hdr)
        try:
            validate_sg(hdr,sense.raw[:hdr.sb_len_wr])
        except OSError as exc:
            raise OSError(f'{exc} ATA {command:02X}/{features:02X}, durum {hdr.status:02X}, sense {sense.raw[:hdr.sb_len_wr].hex()}') from exc
        self.device.check_fd()
        return buf.raw

    def nvme(self,opcode,dw10,dw12,dw13,payload=None,size=512):
        allowed={(0xc1,0x80,0x1234ff,1,512),(0xc2,0x400,0x123486,8,4096),(0xc2,0x80,0x123436,1,512)}
        if (opcode,dw10,dw12,dw13,size) not in allowed:raise ValueError('NAND NVMe komutu izin listesinde değil.')
        if getattr(self.device,'read_only',False) and payload is not None:
            raise ValueError('Salt okunur modda özel NVMe gönderimi atlandı.')
        if opcode==0xc1:
            if not isinstance(payload,bytes) or len(payload)!=512:raise ValueError('NAND NVMe tanı isteği eksik.')
            fixed=bytearray(512);fixed[:3]=bytes([0xff,0xe5,payload[2]])
            if payload[2] not in (0x86,0x36) or payload[3]>7 or payload[4]>7:raise ValueError('NAND NVMe alt komutu geçersiz.')
            if payload[2]==0x86 and (payload[3] or payload[4]):raise ValueError('NAND başlık isteği geçersiz.')
            fixed[3:5]=payload[3:5]
            if payload!=bytes(fixed):raise ValueError('NAND NVMe tanı yükü geçersiz.')
        elif payload is not None:raise ValueError('NAND okuma komutuna yazma yükü verilemez.')
        timeout=self.timeout();import fcntl
        buf=ctypes.create_string_buffer(payload or bytes(size),size)
        cmd=bytearray(struct.pack('<BBHIIIQQ10I',opcode,0,0,0,0,0,0,ctypes.addressof(buf),0,size,dw10,0,dw12,dw13,0,0,timeout,0))
        result=fcntl.ioctl(self.device.fd,0xc0484e41,cmd,True)
        if result!=0:raise OSError('NAND NVMe komutu reddedildi: '+str(result))
        self.device.check_fd();return buf.raw

    def capture(self,base,label,data):
        base['responses'].append({'query':label,'hex':data.hex(),'bytes':len(data)})

    def add_bank(self,base,label,value):
        if len(set(value))==1 and value[0] in (0,255):return
        row=decode_id(bytes(value));row['bank']=label;base['banks'].append(row)

    def require_native_sata(self):
        path=(Path('/sys/dev/block')/f'{os.major(self.device.rdev)}:{os.minor(self.device.rdev)}'/'device').resolve(strict=True)
        if any(x.startswith('usb') for x in path.parts) or not any(re.fullmatch('ata[0-9]+',x) for x in path.parts):
            raise ValueError('NAND için doğrudan dahili SATA bağlantısı gerekli.')

    def require_map1202(self):
        link=(Path('/sys/dev/block')/f'{os.major(self.device.rdev)}:{os.minor(self.device.rdev)}'/'device').resolve(strict=True)
        pci=next((x for x in [link,*link.parents] if re.fullmatch(r'[0-9a-f]{4}:[0-9a-f]{2}:[0-9a-f]{2}\.[0-7]',x.name)),None)
        if pci is None or (pci/'vendor').read_text().strip().lower()!='0x1e4b' or (pci/'device').read_text().strip().lower()!='0x1202':
            raise ValueError('MAP1202 PCI kimliği donanımdan doğrulanamadı; özel komut gönderilmedi.')
        name=Path(self.device.path).name;m=re.fullmatch(r'(nvme[0-9]+)n[0-9]+',name)
        if not m or len([p for p in Path('/sys/block').glob(m[1]+'n*') if re.fullmatch(m[1]+r'n[0-9]+',p.name)])!=1:
            raise ValueError('NAND için tek ad alanlı NVMe gerekli.')

    def maxio_nvme(self,base):
        self.require_map1202()
        payload=bytearray(512);payload[:3]=bytes([0xff,0xe5,0x86])
        self.nvme(0xc1,0x80,0x1234ff,1,bytes(payload));data=self.nvme(0xc2,0x400,0x123486,8,size=4096)
        self.capture(base,'maxio-controller',data)
        if not re.search(rb',MAP1202(?![0-9])',data):raise ValueError('MAP1202 yanıt imzası doğrulanamadı.')
        base['controller']='MAP1202';base['method']='maxio-nvme-c1-c2';errors=0;queried=0
        for ch in range(8):
            for ce in range(8):
                self.timeout();payload=bytearray(512);payload[:5]=bytes([0xff,0xe5,0x36,ch,ce])
                try:
                    self.nvme(0xc1,0x80,0x1234ff,1,bytes(payload));reply=self.nvme(0xc2,0x80,0x123436,1)
                    self.capture(base,f'ch{ch}-ce{ce}',reply);self.add_bank(base,f'CH{ch}/CE{ce}',reply[:8])
                except OSError as exc:
                    errors+=1;base['errors'].append(f'CH{ch}/CE{ce}: {exc}')
                queried+=1
        base['queried_slots']=queried;base['scan_complete']=queried==64 and errors==0 and bool(base['banks'])

    def maxio_sata(self,base):
        self.require_native_sata();payload=bytearray(512);payload[:4]=bytes([0xff,0xe5,0x86,3])
        self.ata(0x88,0x12,1,0xff,0,0,bytes(payload));data=self.ata(0x86,0x86,8,0x12,0,0,size=4096)
        self.capture(base,'maxio-sata-controller',data)
        if not (b',MA1102' in data or b',DM1102' in data):raise ValueError('MAS1102 yanıt imzası doğrulanamadı.')
        base['controller']='MAS1102';base['method']='maxio-sata-vendor-fid';entries=[x for x in data[0x474:0x494] if x!=255]
        if not entries or any(x>63 for x in entries):raise ValueError('MAS1102 NAND kanal tablosu geçersiz.')
        for entry in dict.fromkeys(entries):
            payload=bytearray(512);payload[:3]=bytes([0xff,0xe5,0x36]);payload[7]=entry>>3;payload[0x1c]=entry
            self.ata(0x88,0x12,0x34,0xff,0,0,bytes(payload));reply=self.ata(0x86,0x36,0x34,0x12,0,0)
            self.capture(base,f'mas-entry-{entry}',reply);self.add_bank(base,f'Entry{entry}',reply[:7])
        base['scan_complete']=len(base['banks'])==len(entries) and len(entries)==len(set(entries))

    def smi_after_trim(self,base):
        # R1/R5 may just be user sectors. Never export their contents.
        self.require_native_sata()
        if self.device.read_only or self.device.logical_sector!=512:
            raise ValueError('R1/R5 için 512 bayt sektör ve silme yetkisi gerekli.')
        matches=[]
        for mid,label in ((0,'R1'),(0x55,'R5')):
            checks=base.setdefault('checks',{})
            checks[label]='Okuma tamamlanmadı'
            def read():
                return self.ata(0x20,0,1,0xaa,mid,0)
            data=read()
            checks[label]='Geçerli kimlik tablosu yok'
            if len(data)!=512 or any(b not in (0,255) for b in data[128:]):continue
            ids=[]
            for i in range(0,128,8):
                bank=data[i:i+8]
                if bank in (bytes(8),b'\xff'*8):break
                if not decode_id(bank).get('cell_type'):break
                ids.append(bank)
            if len(ids)<2 or len(set(ids))!=1 or any(b not in (0,255) for b in data[len(ids)*8:]):continue
            checks[label]='Tekrar doğrulanamadı'
            if read()==data:
                matches.append(ids[0])
                checks[label]='Tekrarlı kimlik tablosu bulundu'
        if len(matches)!=2 or matches[0]!=matches[1]:
            raise ValueError('R1/R5 tutarlı Flash ID tablosu vermedi.')
        self.add_bank(base,'SMI-R1-R5-deneysel',matches[0])

    def smi_smart(self,base):
        self.require_native_sata()
        base['method']='SMI SMART Flash ID (deneysel)'
        def read():
            return self.ata(0xb0,0,1,0,0x4f,0xc2,size=512)
        data=read()
        self.capture(base,'smi-smart-fid',data)
        base.setdefault('checks',{})['SMART Flash ID']=data[:8].hex(' ').upper()
        if len(data)!=512 or not decode_id(data[:8]).get('cell_type'):
            raise ValueError('SMI SMART Flash ID tanınmadı.')
        again=read()
        self.capture(base,'smi-smart-fid-repeat',again)
        if again[:8]!=data[:8]:
            raise ValueError('SMI SMART Flash ID tekrar doğrulanamadı.')
        # Consecutive IDs must agree before a cell type can be inferred.
        for offset in range(0,512,8):
            value=data[offset:offset+8]
            if len(set(value))==1 and value[0] in (0,255):break
            if not decode_id(value).get('cell_type') or again[offset:offset+8]!=value:break
            self.add_bank(base,f'SMI-SMART-ID-{offset//8}',value)

    def smi_sata(self,base):
        self.require_native_sata();payload=bytearray(512);payload[:2]=bytes([0xf0,0x20])
        base['method']='SMI SATA • hazırlık'
        self.ata(0xf0,0x55,1,0xaa,0x55,0,bytes(payload))
        base['method']='SMI SATA • Flash ID okuma'
        data=self.ata(0xf0,0x20,2,0,0,0,size=1024)
        self.capture(base,'smi-f0-20',data);base['method']='smi-f0-20-single-id-experimental'
        base.setdefault('checks',{})['SMI F0 yanıtı']='Durum %02X'%data[4]
        if data[4]!=2:raise ValueError('SMI çalışan firmware yanıtı doğrulanamadı; ROM/üretim modu denenmedi.')
        self.add_bank(base,'SMI-ID-0x20',data[0x20:0x28])
        # Known production layout exposes an ID here, not a verified complete per-die map for XT2/XT3.
        base['scan_complete']=False
