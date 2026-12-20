# -*- coding: utf-8 -*-
#
#   voidbr_sddm_aba.py
#   Created: seg 23 nov 2026 01:40:00 -04
#   Updated: dom 20 dez 2026 06:51:45 -04
#
#   Copyright (c) 2026, Vilmar Catafesta <vcatafesta@gmail.com>
#   Copyright (c) 2026, VoidLinuxBR Team
#   Assembled By Vilmar Catafesta for the VoidBR project.
#   All rights reserved.
#
#   ChangeLog:
#   - v1.0 (2026-11-23): Versão inicial — aba "Tela de login" compartilhada
#     pelos voidbr-*-tweaks (sway, labwc, xfce, gnome, enlightenment): temas
#     do SDDM com prévia, Testar (sddm-greeter --test-mode), fundo próprio e
#     Aplicar pelo pkexec voidbr-sddm-theme.
#   - v1.1 (2026-11-23): Um Aplicar só: nos tweaks com "✅ Aplicar" geral
#     (criar_aba(janela, com_botao=False)) é ele que troca a tela de login;
#     antes a aba tinha um botão próprio no fim da página e o Aplicar geral
#     dizia "Nada mudou". pendente() / aplicar() / ocupado para o app usar.
#   - v1.2 (2026-12-10): Textos traduzidos (gettext, domínio voidbr_sddm_aba): a aba
#     segue o idioma do sistema, como o resto dos voidbr-*-tweaks.
#   - v1.3 (2026-12-12): O botão "Escolher imagem…" não abria a janela: o parâmetro
#     "_" do _escolher_imagem escondia a função de tradução.
#   - v1.4 (2026-12-20): Depois de aplicar, além da linha de status, um diálogo
#     como o do "Idioma e região": deu certo (tema, quando aparece, "Depois" /
#     "Sair agora") ou não deu (o motivo). Sair usa o sair_da_sessao() do
#     voidbr_regiao_aba (voidbr-utils); sem ele, o diálogo só tem "OK".
#   - v1.5 (2026-12-20): O "👁️ Testar" ocupa a tela inteira e não tem botão de
#     fechar: agora fecha sozinho em 20 s, e o rodapé mostra antes o atalho de
#     fechar janela do ambiente (Super + C no Hyprland, Alt + F4 no XFCE...).
#     Testar de novo fecha o teste anterior.
#   - v1.6 (2026-12-20): Botões "👁️ Testar" e "✅ Aplicar" embaixo, lado a lado,
#     na barra do app (criar_aba(janela, barra_fora=True) + instalar()): só
#     aparecem nesta aba, e a barra do app (Usuário, Perfis, Padrão…) some aqui.
#     O Aplicar desta aba troca só a tela de login (o Aplicar geral não mexe
#     mais nela) e fica cinza quando o tema e o fundo escolhidos já estão em
#     uso. O Testar mostra o tema já com a imagem de fundo escolhida (cópia do
#     tema numa pasta temporária, sem senha). Linha "Em uso / Escolhido" no
#     lugar de "Tema atual". Dicas (tooltips) nos botões e no fundo.
#
#   Licença BSD (a mesma dos voidbr-*-tweaks).
##############################################################################
"""
Aba "Tela de login" dos VoidBR Tweaks.

Uso no app (GTK4):
    sys.path.insert(0, "/usr/lib/voidbr")
    import voidbr_sddm_aba
    aba = voidbr_sddm_aba.criar_aba(janela, com_botao=False)   # Gtk.Widget

    com_botao=False: o app tem um "Aplicar" geral; no clique dele, chame
        if aba.pendente(): aba.aplicar()
    e não mostre "Nada mudou" enquanto aba.ocupado for True.
    com_botao=True (padrão): a aba tem o próprio botão Aplicar.

A troca de tema é do sistema (afeta todos os usuários), por isso vai pelo
"pkexec voidbr-sddm-theme aplicar", que pede a senha de administrador.
"""

import gettext
import os
import re
import shutil
import subprocess
import tempfile
import threading

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk, GLib, Gio  # noqa: E402

VERSAO = "1.6"
_ = gettext.translation("voidbr_sddm_aba", "/usr/share/locale", fallback=True).gettext
AJUDANTE = "/usr/bin/voidbr-sddm-theme"

try:  # encerrar a sessão do jeito de cada ambiente (voidbr-utils)
    from voidbr_regiao_aba import sair_da_sessao
except ImportError:
    sair_da_sessao = None
PAPEL_EXT = (".avif", ".jpg", ".jpeg", ".png", ".webp", ".svg")
TESTE_SEGUNDOS = 20  # o "👁️ Testar" fecha sozinho depois disto

# atalho de fechar janela de cada ambiente (procurado no XDG_CURRENT_DESKTOP,
# XDG_SESSION_DESKTOP e DESKTOP_SESSION); os de cada voidbr-*-config
ATALHO_FECHAR = [
    ("hyprland", "Super + C"), ("sway", "Super + Shift + Q"), ("mango", "Super + Q"),
    ("labwc", "Super + Q"), ("river", "Super + Q"), ("cosmic", "Super + Q"),
    ("xfce", "Alt + F4"), ("gnome", "Alt + F4"), ("kde", "Alt + F4"),
    ("plasma", "Alt + F4"), ("enlightenment", "Alt + F4"),
]


def atalho_fechar():
    """Atalho de fechar janela da sessão atual, ou None se não souber."""
    sessao = ":".join(os.environ.get(v, "") for v in
                      ("XDG_CURRENT_DESKTOP", "XDG_SESSION_DESKTOP", "DESKTOP_SESSION")).lower()
    for nome, atalho in ATALHO_FECHAR:
        if nome in sessao:
            return atalho
    return None

CSS = """
.cartao-tema { background: #2a2b3a; border-radius: 12px; padding: 8px; border: 2px solid transparent; }
.cartao-tema:hover { border-color: #4b4e66; }
flowboxchild:selected .cartao-tema { border-color: #7aa2f7; background: #2f3450; }
flowboxchild:selected, flowboxchild:focus { background: transparent; outline: none; }
.nome-tema { font-weight: bold; color: #f1f1f1; }
.tema-em-uso { color: #9ece6a; font-size: 11px; font-weight: bold; }
.sem-previa { background: #1a1b26; border-radius: 8px; color: #565f89; }
.info-login { color: #9ece6a; font-weight: bold; }
.barra-login button.botao-verde:disabled { background: #2a2b3a; box-shadow: none; }
.barra-login button.botao-verde:disabled label { color: #6b7280; }
"""


def ajudante(*args):
    try:
        r = subprocess.run([AJUDANTE, *args], capture_output=True, text=True, timeout=15)
        return r.stdout if r.returncode == 0 else ""
    except (OSError, subprocess.TimeoutExpired):
        return ""


def temas():
    """[(nome, título, prévia ou "", qt)] dos temas instalados."""
    lista = []
    for linha in ajudante("listar").splitlines():
        partes = linha.split("|")
        if len(partes) == 4:
            lista.append(tuple(partes))
    return sorted(lista, key=lambda t: t[1].lower())


def greeter(qt):
    """sddm-greeter-qt6 para tema Qt6; sddm-greeter (Qt5) para os outros."""
    nomes = ["sddm-greeter-qt6", "sddm-greeter"] if qt == "6" else ["sddm-greeter",
                                                                      "sddm-greeter-qt6"]
    for n in nomes:
        if shutil.which(n):
            return n
    return None


def papel_sugerido():
    """O papel de parede do usuário, se der para saber (link do VoidBR)."""
    for c in ("~/.local/share/backgrounds/current", "~/.local/share/backgrounds/void.png"):
        c = os.path.realpath(os.path.expanduser(c))
        if os.path.isfile(c) and c.lower().endswith(PAPEL_EXT):
            return c
    return ""


class AbaLogin(Gtk.Box):
    def __init__(self, janela, com_botao=True, barra_fora=False):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.janela = janela
        # barra_fora: Testar e Aplicar ficam na barra de baixo do app (instalar())
        # e este Aplicar troca só a tela de login; com_botao: botão próprio aqui
        self.barra_fora = barra_fora
        self.com_botao = com_botao or barra_fora
        self.ocupado = False
        self.lista, self.atual, self.papel_inicial = [], "", ""
        for lado in ("top", "bottom", "start", "end"):
            getattr(self, f"set_margin_{lado}")(14)
        prov = Gtk.CssProvider()
        prov.load_from_data(CSS.encode("utf-8"))
        Gtk.StyleContext.add_provider_for_display(janela.get_display(), prov,
                                                  Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 2)

        secao = Gtk.Label(label=_("Tema da tela de login"), xalign=0)
        secao.add_css_class("secao")
        self.append(secao)
        dica = Gtk.Label(label=_("A tela onde se digita a senha ao ligar o computador. Vale para "
                                 "todos os usuários e pede a senha de administrador."),
                         xalign=0, wrap=True)
        dica.add_css_class("dica")
        self.append(dica)

        self.grade = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.SINGLE, homogeneous=True,
                                 max_children_per_line=3, min_children_per_line=2,
                                 column_spacing=10, row_spacing=10)
        self.grade.connect("selected-children-changed", lambda *_a: self._ao_escolher())
        self.append(self.grade)

        secao2 = Gtk.Label(label=_("Fundo"), xalign=0)
        secao2.add_css_class("secao")
        self.append(secao2)
        linha = Gtk.Box(spacing=10)
        r = Gtk.Label(label=_("Usar uma imagem minha no fundo"), xalign=0, hexpand=True)
        r.add_css_class("rotulo-campo")
        self.w_papel = Gtk.Switch(valign=Gtk.Align.CENTER,
                                  tooltip_text=_("Ligada: a tela de login usa a imagem escolhida. "
                                                 "Desligada: usa o fundo do próprio tema."))
        self.w_papel.connect("notify::active", lambda *_a: self._atualizar_papel())
        linha.append(r)
        linha.append(self.w_papel)
        self.append(linha)
        linha2 = Gtk.Box(spacing=10)
        self.l_papel = Gtk.Label(xalign=0, hexpand=True, wrap=True)
        self.l_papel.add_css_class("dica")
        self.b_papel = Gtk.Button(label=_("📂 Escolher imagem…"),
                                  tooltip_text=_("Escolhe a imagem de fundo da tela de login "
                                                 "(AVIF, JPG, PNG, WebP ou SVG)."))
        self.b_papel.connect("clicked", self._escolher_imagem)
        linha2.append(self.l_papel)
        linha2.append(self.b_papel)
        self.append(linha2)
        self.papel = papel_sugerido()

        # "Em uso: … · Escolhido: …"
        self.st = Gtk.Label(xalign=0, wrap=True)
        self.st.add_css_class("info-login")
        caixa = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        caixa.add_css_class("caixa-status")
        caixa.append(self.st)
        self.append(caixa)

        self.barra = Gtk.Box(spacing=8, halign=Gtk.Align.END)
        self.barra.add_css_class("barra-login")
        self.b_testar = Gtk.Button(label=_("👁️ Testar"),
                                   tooltip_text=_("Abre o tema escolhido numa janela, sem trocar "
                                                  "nada e sem pedir senha. Fecha sozinho em %d s.")
                                   % TESTE_SEGUNDOS)
        self.b_testar.add_css_class("botao-azul")
        self.b_testar.connect("clicked", lambda *_a: self._testar())
        self.barra.append(self.b_testar)
        self.b_aplicar = None
        if self.com_botao:
            self.b_aplicar = Gtk.Button(label=_("✅ Aplicar") if barra_fora
                                        else _("🔐 Aplicar na tela de login"))
            self.b_aplicar.add_css_class("botao-verde")
            self.b_aplicar.connect("clicked", lambda *_a: self.aplicar())
            self.barra.append(self.b_aplicar)
        if not barra_fora:
            self.append(self.barra)

        self.recarregar()

    # ----- temas -----

    def _cartao(self, nome, titulo, previa, em_uso):
        caixa = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        caixa.add_css_class("cartao-tema")
        if previa:
            img = Gtk.Picture.new_for_filename(previa)
            if hasattr(img, "set_content_fit"):
                img.set_content_fit(Gtk.ContentFit.COVER)
            img.set_size_request(200, 112)
        else:
            img = Gtk.Label(label=_("sem prévia\n(use Testar)"), justify=Gtk.Justification.CENTER)
            img.add_css_class("sem-previa")
            img.set_size_request(200, 112)
        caixa.append(img)
        rotulo = Gtk.Label(label=titulo, xalign=0, ellipsize=3)
        rotulo.add_css_class("nome-tema")
        caixa.append(rotulo)
        uso = Gtk.Label(label=_("✔ em uso") if em_uso else nome, xalign=0)
        uso.add_css_class("tema-em-uso" if em_uso else "dica")
        caixa.append(uso)
        return caixa

    def recarregar(self):
        if not os.access(AJUDANTE, os.X_OK):
            self.status(_("⚠️ voidbr-sddm-theme não encontrado (pacote voidbr-sddm-themes)."))
            self.b_testar.set_sensitive(False)
            if self.b_aplicar is not None:
                self.b_aplicar.set_sensitive(False)
            return
        while (filho := self.grade.get_first_child()) is not None:
            self.grade.remove(filho)
        self.lista = temas()
        self.atual = ajudante("atual").strip()
        for i, (nome, titulo, previa, _qt) in enumerate(self.lista):
            self.grade.append(self._cartao(nome, titulo, previa, nome == self.atual))
            if nome == self.atual:
                self.grade.select_child(self.grade.get_child_at_index(i))
        # fundo próprio já aplicado neste tema? (theme.conf.user do voidbr-sddm-theme)
        self.papel_inicial = ""
        if self.atual:
            dir_tema = f"/usr/share/sddm/themes/{self.atual}"
            try:
                with open(f"{dir_tema}/theme.conf.user", encoding="utf-8") as f:
                    if f.readline().startswith("# voidbr-sddm-theme"):
                        for arq in os.listdir(dir_tema):
                            if arq.startswith("voidbr-papel."):
                                self.papel_inicial = f"{dir_tema}/{arq}"
            except OSError:
                pass
        if self.papel_inicial:
            self.papel = self.papel_inicial
        self.w_papel.set_active(bool(self.papel_inicial))
        self._atualizar_papel()
        self._info()
        self._atualizar_botoes()

    def escolhido(self):
        sel = self.grade.get_selected_children()
        if not sel:
            return None
        return self.lista[sel[0].get_index()]

    def _ao_escolher(self):
        self._info()
        self._atualizar_botoes()

    def _titulo(self, nome):
        for t in self.lista:
            if t[0] == nome:
                return t[1]
        return nome or _("padrão do SDDM")

    def _info(self):
        """Linha "Em uso: … · Escolhido: …" (muda ao clicar nos temas)."""
        t = self.escolhido()
        uso = self._titulo(self.atual)
        if not t or t[0] == self.atual:
            self.st.set_text(_("Em uso: %s (é o escolhido)") % uso)
        else:
            self.st.set_text(_("Em uso: %(uso)s  ·  Escolhido: %(esc)s") % {"uso": uso, "esc": t[1]})

    # ----- fundo -----

    def _atualizar_papel(self):
        ligado = self.w_papel.get_active()
        self.b_papel.set_sensitive(ligado)
        if not ligado:
            self.l_papel.set_text(_("Fica o fundo próprio do tema."))
        elif self.papel:
            self.l_papel.set_text(os.path.basename(self.papel))
        else:
            self.l_papel.set_text(_("Escolha a imagem."))
        if hasattr(self, "b_testar"):  # ainda montando a aba
            self._atualizar_botoes()

    def _escolher_imagem(self, *_args):
        dlg = Gtk.FileDialog(title=_("Fundo da tela de login"), modal=True)
        filtro = Gtk.FileFilter()
        filtro.set_name(_("Imagens"))
        for ext in PAPEL_EXT:
            filtro.add_pattern("*" + ext)
            filtro.add_pattern("*" + ext.upper())
        filtros = Gio.ListStore.new(Gtk.FileFilter)
        filtros.append(filtro)
        dlg.set_filters(filtros)
        pasta = os.path.dirname(self.papel) if self.papel else \
            GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_PICTURES)
        if pasta and os.path.isdir(pasta):
            dlg.set_initial_folder(Gio.File.new_for_path(pasta))

        def fim(d, res):
            try:
                arq = d.open_finish(res)
            except GLib.Error:
                return
            if arq.get_path():
                self.papel = arq.get_path()
                self._atualizar_papel()
        dlg.open(self.janela, None, fim)

    # ----- botões -----

    def status(self, texto):
        self.st.set_text(texto)
        return False

    def _botoes(self, ligados):
        if ligados:
            self._atualizar_botoes()
            return
        self.b_testar.set_sensitive(False)
        if self.b_aplicar is not None:
            self.b_aplicar.set_sensitive(False)

    def _atualizar_botoes(self):
        """Testar com um tema escolhido; Aplicar só quando há o que trocar (cinza:
        o tema e o fundo escolhidos já estão em uso)."""
        self.b_testar.set_sensitive(not self.ocupado and self.escolhido() is not None)
        if self.b_aplicar is None:
            return
        mudou = self._mudou()
        self.b_aplicar.set_sensitive(not self.ocupado and mudou)
        if mudou:
            self.b_aplicar.set_tooltip_text(_("Troca a tela de login pelo tema escolhido. Pede a "
                                              "senha de administrador. Aparece ao sair da sessão "
                                              "ou reiniciar."))
        else:
            self.b_aplicar.set_tooltip_text(_("Nada para aplicar: o tema e o fundo escolhidos já "
                                              "estão em uso."))

    def instalar(self, abas, pagina, caixa):
        """Põe Testar e Aplicar no fim de `caixa` (a barra de baixo do app) e os
        mostra só enquanto a aba de índice `pagina` do Gtk.Notebook estiver aberta.
        A barra do próprio app some nesta aba pelo esconder_na_aba() do voidbr-utils."""
        caixa.append(self.barra)
        if pagina is None:
            self.barra.set_visible(False)
            return

        def trocar(_nb, _w, n):
            self.barra.set_visible(n == pagina)
        abas.connect("switch-page", trocar)
        trocar(abas, None, abas.get_current_page())

    def pendente(self):
        """Para o ✅ Aplicar geral do app: com os botões próprios (barra_fora), a tela
        de login é trocada só pelo Aplicar desta aba."""
        if self.barra_fora:
            return False
        return self._mudou()

    def _mudou(self):
        """True se a tela mostra algo diferente do que está aplicado."""
        t = self.escolhido()
        if not t or not os.access(AJUDANTE, os.X_OK):
            return False
        ligado = self.w_papel.get_active()
        if t[0] != self.atual or ligado != bool(self.papel_inicial):
            return True
        return ligado and self.papel != self.papel_inicial

    def _testar(self):
        t = self.escolhido()
        if not t:
            self._avisar(_("ℹ️ Escolha um tema primeiro."))
            return
        prog = greeter(t[3])
        if not prog:
            self._avisar(_("⚠️ sddm-greeter não encontrado."))
            return
        self._fechar_teste()  # um teste por vez
        dir_tema = self._copia_para_teste(t[0])
        atalho = atalho_fechar()
        if atalho:
            aviso = _("👁️ Testando %(tema)s: fecha sozinho em %(seg)d s, ou feche antes "
                      "com %(atalho)s.") % {"tema": t[1], "seg": TESTE_SEGUNDOS, "atalho": atalho}
        else:
            aviso = _("👁️ Testando %(tema)s: fecha sozinho em %(seg)d s, ou feche antes "
                      "pelo atalho de fechar janela.") % {"tema": t[1], "seg": TESTE_SEGUNDOS}
        self._avisar(aviso)
        try:
            proc = subprocess.Popen([prog, "--test-mode", "--theme", dir_tema],
                                    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL, start_new_session=True)
        except OSError as e:
            self._avisar(f"⚠️ {e}")
            return
        self.teste = proc
        GLib.timeout_add_seconds(TESTE_SEGUNDOS, self._fim_teste, proc, t[1])

    def _copia_para_teste(self, nome):
        """Pasta do tema para o teste: com a chave "Usar uma imagem minha no fundo"
        ligada, uma cópia do tema numa pasta temporária com a imagem escolhida (o
        mesmo que o voidbr-sddm-theme grava ao aplicar); desligada, uma cópia sem
        o fundo aplicado antes. Sem senha e sem mexer no sistema. Se não der para
        copiar, testa o tema instalado."""
        origem = f"/usr/share/sddm/themes/{nome}"
        try:
            self._apagar_copia()
            self.pasta_teste = tempfile.mkdtemp(prefix="voidbr-sddm-teste-")
            destino = os.path.join(self.pasta_teste, nome)
            shutil.copytree(origem, destino, symlinks=True)
            # tira o fundo aplicado antes (theme.conf.user gerado pelo voidbr-sddm-theme)
            conf_user = os.path.join(destino, "theme.conf.user")
            try:
                with open(conf_user, encoding="utf-8") as f:
                    if f.readline().startswith("# voidbr-sddm-theme"):
                        os.remove(conf_user)
            except OSError:
                pass
            for arq in os.listdir(destino):
                if arq.startswith("voidbr-papel."):
                    os.remove(os.path.join(destino, arq))
            if self.w_papel.get_active() and self.papel and os.path.isfile(self.papel):
                chave = None
                with open(os.path.join(destino, "theme.conf"), encoding="utf-8",
                          errors="replace") as f:
                    for linha in f:
                        m = re.match(r"^(background|Background|wallpaper)=", linha)
                        if m:
                            chave = m.group(1)
                            break
                if chave:
                    ext = os.path.splitext(self.papel)[1].lower().lstrip(".") or "png"
                    shutil.copyfile(self.papel, os.path.join(destino, f"voidbr-papel.{ext}"))
                    with open(conf_user, "w", encoding="utf-8") as f:
                        f.write(f"# voidbr-sddm-theme (teste)\n[General]\n"
                                f"{chave}=voidbr-papel.{ext}\n")
            return destino
        except OSError:
            self._apagar_copia()
            return origem

    def _apagar_copia(self):
        pasta = getattr(self, "pasta_teste", None)
        if pasta:
            shutil.rmtree(pasta, ignore_errors=True)
        self.pasta_teste = None

    def _fechar_teste(self):
        proc = getattr(self, "teste", None)
        if proc is not None and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                pass
        self.teste = None
        self._apagar_copia()

    def _fim_teste(self, proc, nome):
        """Fim dos 20 s: fecha o teste se ainda estiver aberto."""
        if proc.poll() is None:
            proc.terminate()
            self._avisar(_("👁️ Teste de %s fechado.") % nome)
        if getattr(self, "teste", None) is proc:
            self.teste = None
            self._apagar_copia()
        return False

    def _avisar(self, texto):
        """Mensagem no rodapé do app; sem ele (aba sozinha), na linha da aba."""
        if hasattr(self.janela, "status"):
            self.janela.status(texto)
        else:
            self.status(texto)
        return False

    def aplicar(self):
        t = self.escolhido()
        if not t:
            self._avisar(_("ℹ️ Escolha um tema primeiro."))
            return
        cmd = ["pkexec", AJUDANTE, "aplicar", t[0]]
        if self.w_papel.get_active():
            if not self.papel:
                self._avisar(_("ℹ️ Tela de login: escolha a imagem do fundo (ou desligue a opção)."))
                return
            cmd += ["--papel", self.papel]
        else:
            cmd += ["--sem-papel"]
        self._botoes(False)
        self.ocupado = True
        self._avisar(_("🔐 Tela de login: esperando a senha de administrador…"))

        def tarefa():
            try:
                r = subprocess.run(cmd, capture_output=True, text=True)
                ok, msg = r.returncode == 0, (r.stderr or r.stdout).strip()
                if r.returncode in (126, 127) and not msg:
                    msg = _("senha não confirmada")
            except OSError as e:
                ok, msg = False, str(e)
            GLib.idle_add(self._fim, ok, t, msg)
        threading.Thread(target=tarefa, daemon=True).start()

    def _fim(self, ok, t, msg):
        self.ocupado = False
        self._botoes(True)
        if ok:
            self.recarregar()
            self._avisar(_("✅ Tela de login: %s. Aparece no próximo login ou ao reiniciar.") % t[1])
            fundo = (_("com a imagem de fundo escolhida") if self.w_papel.get_active()
                     else _("com o fundo do próprio tema"))
            texto = _("Tema: %(tema)s (%(fundo)s).\n\n"
                      "A nova tela de login aparece quando você sair da sessão ou "
                      "reiniciar o computador.\n\n"
                      "Para ver agora sem sair, use o botão \"👁️ Testar\".") % {
                          "tema": t[1], "fundo": fundo}
            dialogo_fim(self.get_root(), _("✅ Tela de login trocada"), texto,
                        sair=sair_da_sessao is not None)
        else:
            limpo = re.sub(r"\x1b\[[0-9;]*m", "", msg) or _("erro desconhecido")
            self._avisar(_("⚠️ Tela de login não trocou: %s") % limpo)
            dialogo_fim(self.get_root(), _("⚠️ A tela de login não foi trocada"),
                        _("Motivo: %s\n\nNada mudou na tela de login. Tente de novo.") % limpo,
                        sair=False)
        return False


def dialogo_fim(raiz, titulo, texto, sair):
    """Diálogo depois de aplicar. Com sair=True: "Depois" fecha e "Sair agora"
    encerra a sessão (a nova tela de login aparece em seguida); sem: só "OK"."""
    botoes = [_("Depois"), _("Sair agora")] if sair else [_("OK")]

    def escolheu(indice):
        if sair and indice == 1 and not sair_da_sessao():
            aviso = Gtk.AlertDialog(message=_("⚠️ Não consegui sair da sessão sozinho. "
                                              "Saia pelo menu do sistema e entre de novo."),
                                    modal=True) if hasattr(Gtk, "AlertDialog") else None
            if aviso:
                aviso.show(raiz)

    if hasattr(Gtk, "AlertDialog"):  # GTK 4.10+
        dlg = Gtk.AlertDialog(message=titulo, detail=texto, modal=True, buttons=botoes,
                              cancel_button=0, default_button=len(botoes) - 1)

        def fim(d, res):
            try:
                escolheu(d.choose_finish(res))
            except GLib.Error:
                pass
        dlg.choose(raiz, None, fim)
        return
    dlg = Gtk.MessageDialog(transient_for=raiz, modal=True,
                            message_type=Gtk.MessageType.INFO, text=titulo,
                            secondary_text=texto)
    for i, rotulo in enumerate(botoes):
        dlg.add_button(rotulo, i)

    def resposta(d, r):
        d.destroy()
        if r >= 0:
            escolheu(r)
    dlg.connect("response", resposta)
    dlg.present()


def criar_aba(janela, com_botao=True, barra_fora=False):
    """barra_fora=True: Testar e Aplicar vão para a barra de baixo do app; o app
    chama aba.instalar(abas, pagina, caixa) depois de montar a barra dele."""
    return AbaLogin(janela, com_botao, barra_fora)
