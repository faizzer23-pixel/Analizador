import threading
from kivy.app import App
from kivy.clock import Clock
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.spinner import Spinner
from kivy.uix.textinput import TextInput

import analisis

VERDE, ROJO, GRIS = "00e676", "ff5252", "9e9e9e"


class Raiz(BoxLayout):
    def __init__(self, **kw):
        super().__init__(orientation="vertical", padding=12, spacing=10, **kw)
        fila = BoxLayout(size_hint_y=None, height=110, spacing=8)
        self.simbolo = TextInput(text="EURUSD=X", multiline=False,
                                 font_size=40, write_tab=False)
        self.intervalo = Spinner(text="5m", values=("1m", "5m", "15m", "30m", "1h"),
                                 size_hint_x=0.4, font_size=40)
        fila.add_widget(self.simbolo)
        fila.add_widget(self.intervalo)
        self.add_widget(fila)
        self.boton = Button(text="ANALIZAR", size_hint_y=None, height=130,
                            font_size=44, bold=True)
        self.boton.bind(on_release=self.analizar)
        self.add_widget(self.boton)
        sv = ScrollView()
        self.salida = Label(text="Escribe un símbolo (EURUSD=X, BTC-USD, AAPL) y pulsa ANALIZAR.",
                            markup=True, font_size=34, size_hint_y=None,
                            halign="left", valign="top")
        self.salida.bind(width=lambda *a: setattr(self.salida, "text_size", (self.salida.width, None)),
                         texture_size=lambda *a: setattr(self.salida, "height", self.salida.texture_size[1]))
        sv.add_widget(self.salida)
        self.add_widget(sv)

    def analizar(self, *_):
        self.boton.disabled = True
        self.salida.text = "Descargando datos..."
        s, i = self.simbolo.text.strip(), self.intervalo.text
        threading.Thread(target=self._trabajo, args=(s, i), daemon=True).start()

    def _trabajo(self, s, i):
        try:
            res = analisis.analizar_simbolo(s, i)
            texto = self._formato(s, i, res)
        except Exception as e:
            texto = f"[color={ROJO}]Error: {e}[/color]\nRevisa el símbolo y tu conexión."
        Clock.schedule_once(lambda dt: self._mostrar(texto))

    def _mostrar(self, texto):
        self.salida.text = texto
        self.boton.disabled = False

    def _formato(self, s, i, r):
        lin = [f"[b]{s} | {i} | {r['precio']:.5f}[/b]\n"]
        for nombre, v, motivo in r["votos"]:
            col = VERDE if v > 0 else ROJO if v < 0 else GRIS
            marca = "ALZA" if v > 0 else "BAJA" if v < 0 else " -- "
            lin.append(f"[color={col}][b]{marca}[/b][/color] {nombre}: {motivo}")
        col = VERDE if r["total"] >= 3 else ROJO if r["total"] <= -3 else GRIS
        lin.append(f"\nPuntaje: {r['total']:+d} | ADX {r['adx']:.0f}")
        lin.append(f"[color={col}][b][size=48]{r['senal']}[/size][/b][/color]")
        if r["aviso"]:
            lin.append(f"\n[color=ffb74d]{r['aviso']}[/color]")
        lin.append("\n[color=9e9e9e]Solo análisis, no es asesoría financiera.[/color]")
        return "\n".join(lin)


class AnalizadorApp(App):
    title = "Analizador"

    def build(self):
        return Raiz()


if __name__ == "__main__":
    AnalizadorApp().run()
