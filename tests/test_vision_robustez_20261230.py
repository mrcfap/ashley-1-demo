from pathlib import Path
import cv2
import numpy as np
from PIL import Image
import pytest
from app.vision.reconhecimento_facial import ReconhecimentoFacialAshley
from app.vision.motor_visao import MotorVisaoAshley

@pytest.fixture(scope="module")
def motor():
    return ReconhecimentoFacialAshley()

def conhecido(score=.78):
    return {"classificacao":"conhecido","identidade":"Titular de teste","similaridade":score,"quantidade_rostos":1}

@pytest.mark.parametrize("resultados,esperado", [
    ([conhecido(), conhecido(.72), {"status":"rosto_desfocado"}], "consenso_facial_confirmado"),
    ([conhecido(), {"classificacao":"desconhecido"}, conhecido()], None),
    ([conhecido(), {"status":"multiplos_rostos_detectados"}, conhecido()], "multiplos_rostos_detectados"),
    ([conhecido(), {"status":"rosto_desfocado"}, {"status":"nenhum_rosto_detectado"}], "consenso_facial_insuficiente"),
])
def test_consenso(motor, monkeypatch, resultados, esperado):
    iterator = iter(resultados)
    monkeypatch.setattr(motor,"identificar_conta",lambda *args: next(iterator))
    result = motor.identificar_sequencia(["a","b","c"],1,"Titular de teste")
    assert result.get("status")==esperado
    assert bool(result.get("identidade")) == (esperado=="consenso_facial_confirmado")

def test_modelos_reais_quadro_sem_rosto(motor,tmp_path):
    p=tmp_path/"blank.png"
    cv2.imwrite(str(p),np.zeros((480,640,3),dtype=np.uint8))
    d=motor.detectar(str(p))
    assert d["sucesso"] and d["quantidade_rostos"]==0
    assert d["iluminacao"]=="quadro_escuro"

def test_imagem_corrompida(motor,tmp_path):
    p=tmp_path/"bad.jpg"
    p.write_bytes(b"not image")
    assert motor.detectar(str(p))["status"]=="imagem_invalida"
    with pytest.raises(ValueError):
        MotorVisaoAshley().validar_imagem(str(p))

def test_exif(motor,tmp_path):
    p=tmp_path/"photo.jpg"
    image=Image.new("RGB",(200,120),color="gray")
    exif=image.getexif()
    exif[274]=6
    image.save(p,exif=exif)
    assert motor._ler_imagem(str(p)).shape[:2]==(200,120)
    dados=MotorVisaoAshley().perceber(str(p))
    assert (dados["largura"],dados["altura"])==(120,200)

def test_cadastro_tres_amostras(motor,monkeypatch,tmp_path):
    monkeypatch.setattr(motor,"pasta_perfis",tmp_path)
    monkeypatch.setattr(motor,"tem_perfil_conta",lambda uid:False)
    v=np.ones(128,dtype=np.float32)
    monkeypatch.setattr(motor,"_assinatura_conta",lambda c:("assinatura_gerada",v))
    monkeypatch.delenv("RENDER",raising=False)
    monkeypatch.delenv("ASHLEY_REQUIRE_PERSISTENT_FACE",raising=False)
    assert motor.cadastrar_conta("a",123,None,["b","c"])=="perfil_cadastrado"
    assert motor._assinaturas_arquivo(motor._arquivo_conta(123)).shape==(3,128)

def test_cadastro_rejeita_amostras_conflitantes(motor,monkeypatch,tmp_path):
    monkeypatch.setattr(motor,"pasta_perfis",tmp_path)
    monkeypatch.setattr(motor,"tem_perfil_conta",lambda uid:False)
    v=np.ones(128,dtype=np.float32)
    monkeypatch.setattr(motor,"_assinatura_conta",lambda c:("assinatura_gerada",v if c=="a" else -v))
    assert motor.cadastrar_conta("a",456,None,["b","c"])=="amostras_faciais_inconsistentes"
    assert not motor._arquivo_conta(456).exists()
