"""One fail-closed eligibility rule used by reports and installation handoff."""
CRITICAL = {'media_errors', 'critical_warning', 'ata_5', 'ata_187', 'ata_188', 'ata_197', 'ata_198'}


def installation_decision(session, *, confirmed_failure=False):
    if session.get('mode') == 'read-only':
        return dict(eligible=False,policy='readonly',reasons=['Salt okunur test.'],note='Windows kurulmaz.')
    identity=session.get('target',{}).get('identity',{})
    size=session.get('target',{}).get('bytes')
    safe=(session.get('mode')=='raw-device' and session.get('identity_authorized') is True
          and not session.get('worker_may_still_be_running') and type(size) is int and size>=64*1024**3
          and identity.get('size_bytes')==size and identity.get('serial') and identity.get('model'))
    if safe and confirmed_failure and session.get('status')=='FAIL' and (session.get('error') or {}).get('kind') in ('FioError','FioDataMismatch','DeadlineExceeded'):
        return dict(eligible=True,policy='operator-fail',reasons=['Operatör başarısız test sonrası kurulumu seçti.'],note='Test başarısız kaldı.')
    warning_ok = (safe and session.get('status')=='WARNING' and session.get('version') in ('0.9.4.dev0','0.9.5.dev0','0.9.6.dev0')
                  and all(session.get(k,{}).get('health') in {'PASS','WARNING'} and session[k].get('acquisition_ok') is True
                          for k in ('smart_before','smart_after')))
    reasons = []
    stages = session.get('stages', [])
    if session.get('mode') != 'raw-device' or session.get('identity_authorized') is not True:
        reasons.append('Kimliği doğrulanmış gerçek aygıt testi gerekli; dosya/laboratuvar demosundan Windows kurulmaz.')
    if session.get('status') not in {'PASS', 'WARNING'} or session.get('error'):
        reasons.append('Test başarısız, durdurulmuş veya tamamlanmamış.')
    if session.get('full_capacity_verified') is not True or len(stages) != 6 or any(x.get('status') != 'PASS' for x in stages):
        reasons.append('Altı aşamanın tamamı ve tam kapasite doğrulaması gerekli.')
    size = session.get('target', {}).get('bytes')
    if type(size) is not int or size < 64*1024**3:
        reasons.append('Windows hedefi en az 64 GiB olmalı.')
    if len(stages) == 6 and any(stages[i].get('bytes') != size for i in (2,3,5)):
        reasons.append('Tam kapasite aşamalarının bayt sayıları hedef kapasiteyle uyuşmuyor.')
    if session.get('worker_may_still_be_running'):
        reasons.append('Test işleminin durduğu doğrulanamadı.')
    for key, label in [('smart_before', 'Başlangıç'), ('smart_after', 'Bitiş')]:
        data = session.get(key, {})
        if not warning_ok and (data.get('health') != 'PASS' or data.get('acquisition_ok') is not True):
            reasons.append(label + ' SMART verisi eksik, uyarılı veya başarısız.')
    # NAND/BOM evidence is informational; unknown or conflicting chips do not
    # decide data-test health or installation eligibility.
    try:
        from .health import comparison_rows
    except ImportError:  # Standalone WinPE application
        from health import comparison_rows
    rows = comparison_rows(session)
    for row in rows:
        if warning_ok:
            if row['key'] in CRITICAL and (row['delta'] or 0)>0:
                reasons.append(row['label'] + ': kritik artış.')
            continue
        if row['delta'] is not None and row['delta'] != 0:
            reasons.append(row['label'] + ': sayaç değişti; inceleme gerekli.')
        elif row['key'] in CRITICAL and any(isinstance(v, (int, float)) and v > 0 for v in (row['before'], row['after'])):
            reasons.append(row['label'] + ': mevcut hata/uyarı kaydı var.')
    if warning_ok:
        if any(v.get('delta',0)>0 for k,v in session.get('smart_changes',{}).items() if k in CRITICAL):
            reasons.append('Kritik hata artışı.')
    return {'eligible': not reasons, 'policy': 'complete-test-warning-v2' if warning_ok else 'complete-test-clean-smart-v1',
            'reasons': reasons or (['Test tamamlandı. Uyarılar raporda korunur.'] if warning_ok else ['Altı aşama ve tam kapasite doğrulandı; başlangıç/bitiş SMART kontrolleri uygun.']),
            'note': 'Bu karar yalnız disk testi kapısıdır; Windows donanım uygunluğunu veya kurulumu tamamlandığını göstermez.'}
