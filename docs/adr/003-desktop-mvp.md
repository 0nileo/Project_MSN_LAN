# ADR-003 — Desktop Model-View-Presenter
Estado: aprobado explícitamente.
Decisión: Qt Widgets/PySide6, MVP pragmático, Signals & Slots. Alternativas MVC/MVVM. Presenters solo donde aportan valor, servicios compartidos entre chat y Quick Reply; red asíncrona fuera de ventanas. Consecuencias: UI sustituible, lógica comprobable; evitar exceso de coordinación y asegurar operaciones pesadas fuera de hilo GUI.
