from config.roles import nombre_rol, permite, exigir_permiso


class SesionUsuario:
    """Usuario autenticado: contiene únicamente id_usuario, usuario y rol."""

    def __init__(self, id_usuario, usuario, rol):
        self.id_usuario = id_usuario
        self.usuario = usuario
        self.rol = rol

    @property
    def iniciales(self):
        palabras = self.usuario.strip().split()
        letras = [palabra[:1] for palabra in palabras[:2] if palabra]
        return ''.join(letras).upper()

    @property
    def rol_mostrar(self):
        return nombre_rol(self.rol)

    def puede(self, recurso, accion='consultar'):
        return permite(self.rol, recurso, accion)

    def exigir(self, recurso, accion='consultar'):
        exigir_permiso(self, recurso, accion)

    @property
    def es_administrador(self):
        return self.rol == 'administrador'
