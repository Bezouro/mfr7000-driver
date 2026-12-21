"""Portuguese labels for v1 mfr_history.h projections, independent of live state."""


def label(code):
    if 512 <= code <= 712:
        return f'Bateria · {(code-512)/2:g}%'
    if 768 <= code <= 868:
        return f'RX05 · possível bateria de {code-768}%'
    if code >= 256:
        return {256:'Alerta de porta aberta',257:'Diagnóstico RX24',
                258:'Diagnóstico RX05 · campo 0x13',259:'Diagnóstico RX05 · campo 0x09'}.get(code)
    state = {1:'Trancada',2:'Destrancada',3:'Mecanismo anormal'}.get(code & 15)
    method = {1:'digital',2:'teclado',3:'senha temporária',4:'senha dinâmica',
              5:'tag',7:'acionamento interno'}.get(code >> 4)
    if (code & 15 and not state) or (code >> 4 and not method):
        return None
    if not state and code == 0x70:
        return 'Acionamento interno'
    if method:
        return f'{state or "Acionamento"} · {method}'
    return state
