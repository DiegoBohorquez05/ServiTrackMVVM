import os
import smtplib
from email.message import EmailMessage
from typing import Any, Dict, Optional


class AgenteReactivoCritico:
    """
    Agente reactivo (estímulo -> regla -> acción inmediata).
    Detecta incidentes de severidad interna 'critico' (por encima de la escala
    bajo / medio / alto de la plataforma) y envía una alerta inmediata por
    correo electrónico.
    """

    def __init__(
            self,
            correo_ingeniero: Optional[str] = None,
            smtp_host: Optional[str] = None,
            smtp_port: int = 587,
            smtp_user: Optional[str] = None,
            smtp_password: Optional[str] = None,
    ):
        self.correo_ingeniero = (
                correo_ingeniero
                or os.getenv("CORREO_INGENIERO")
                or os.getenv("SMTP_USER", "")
        )

        self.smtp_host = smtp_host or os.getenv("SMTP_HOST", "smtp.gmail.com")
        self.smtp_port = int(os.getenv("SMTP_PORT", str(smtp_port)))
        self.smtp_user = smtp_user or os.getenv("SMTP_USER", "")
        self.smtp_password = smtp_password or os.getenv("SMTP_PASSWORD", "")

        self.palabras_criticas = [
            "caida",
            "caída",
            "caida total",
            "caída total",
            "servidor caido",
            "servidor caído",
            "ransomware",
            "brecha de seguridad",
            "fuga de datos",
            "produccion detenida",
            "producción detenida",
            "base de datos caida",
            "base de datos caída",
        ]

    @staticmethod
    def _limpiar_texto(valor: Any) -> str:
        if valor is None:
            return ""
        texto = str(valor).strip()
        if texto.lower() in {"nan", "none", "null", "?"}:
            return ""
        return texto

    def evaluar_severidad_interna(self, ticket: Dict[str, Any]) -> str:
        titulo = self._limpiar_texto(ticket.get("titulo")).lower()
        descripcion = self._limpiar_texto(ticket.get("descripcion")).lower()
        categoria = self._limpiar_texto(ticket.get("categoria")).lower()
        impacto_masivo = bool(ticket.get("impacto_masivo", False))

        contenido = f"{titulo} {descripcion}".strip()
        tiene_palabra_critica = any(palabra in contenido for palabra in self.palabras_criticas)

        es_incidente_critico = (
                tiene_palabra_critica
                or (categoria == "seguridad" and impacto_masivo)
                or (categoria == "infraestructura" and impacto_masivo)
        )

        if es_incidente_critico:
            return "critico"

        prioridad_actual = self._limpiar_texto(ticket.get("prioridad")).lower()
        return prioridad_actual if prioridad_actual in {"bajo", "medio", "alto"} else "medio"

    def evaluar_entrada(self, datos: Dict[str, Any]) -> Dict[str, Any]:
        severidad = self.evaluar_severidad_interna(datos)
        return {
            "es_critico": severidad == "critico",
            "severidad_interna": severidad,
        }

    def notificar_incidente_critico(self, detalle: Dict[str, Any]) -> None:
        titulo = self._limpiar_texto(detalle.get("titulo"))
        categoria = self._limpiar_texto(detalle.get("categoria"))
        descripcion = self._limpiar_texto(detalle.get("descripcion"))
        cliente_id = detalle.get("cliente_id", "N/A")
        prioridad_asignada = detalle.get("prioridad_asignada", "alto")

        mensaje = (
            f"🚨 ERROR CRÍTICO - INTERVENCIÓN INMEDIATA\n"
            f"Título: {titulo}\n"
            f"Categoría: {categoria}\n"
            f"Cliente ID: {cliente_id}\n"
            f"Prioridad en plataforma: {prioridad_asignada}\n"
            f"Descripción: {descripcion}"
        )

        self._enviar_correo(
            asunto=f"[CRÍTICO] Error de grado crítico: {titulo}",
            cuerpo=mensaje,
        )

    def procesar_ticket(self, ticket: Dict[str, Any]) -> Dict[str, Any]:
        """
        Evalúa un ticket en formato diccionario y devuelve el diccionario
        actualizado con el estado reactivo y si requiere flujo deliberativo.
        """
        severidad = self.evaluar_severidad_interna(ticket)
        ticket_actualizado = dict(ticket)

        if severidad == "critico":
            ticket_actualizado["prioridad"] = "alto"
            ticket_actualizado["severidad_interna"] = "critico"
            ticket_actualizado["alerta_critica"] = True

            self.notificar_incidente_critico(
                {
                    "titulo": ticket_actualizado.get("titulo"),
                    "descripcion": ticket_actualizado.get("descripcion"),
                    "categoria": ticket_actualizado.get("categoria"),
                    "cliente_id": ticket_actualizado.get("cliente_id"),
                    "prioridad_asignada": "alto",
                }
            )

            ticket_actualizado["requiere_agente_deliberativo"] = False
            ticket_actualizado["estado_agente"] = "ALERTA_REACTIVA_ENVIADA"
            return ticket_actualizado

        ticket_actualizado["severidad_interna"] = severidad
        ticket_actualizado["alerta_critica"] = False
        ticket_actualizado["requiere_agente_deliberativo"] = True
        ticket_actualizado["estado_agente"] = "PENDIENTE_DELIBERATIVO"
        return ticket_actualizado

    def _enviar_correo(self, asunto: str, cuerpo: str) -> None:
        if not self.smtp_user or not self.smtp_password or not self.correo_ingeniero:
            print(f"[SIMULACIÓN CORREO -> {self.correo_ingeniero}]\nAsunto: {asunto}\n{cuerpo}\n")
            return

        try:
            msg = EmailMessage()
            msg["Subject"] = asunto
            msg["From"] = self.smtp_user
            msg["To"] = self.correo_ingeniero
            msg.set_content(cuerpo)

            with smtplib.SMTP(self.smtp_host, self.smtp_port, timeout=10) as server:
                server.starttls()
                server.login(self.smtp_user, self.smtp_password)
                server.send_message(msg)
        except Exception as exc:
            print(f"[ERROR CORREO] No se pudo enviar la alerta: {exc}")