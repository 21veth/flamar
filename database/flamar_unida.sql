-- ZEYVER / flamar - Base limpia para demostracion PostgreSQL 18.6
-- Ejecutar una sola vez en una base nueva y vacia. No incluye DROP ni CREATE DATABASE.
-- Conserva el esquema completo y solo los datos de usuarios y recuperaciones_password.
-- Contiene datos privados y hashes de contrasena: no publicar ni subir a GitHub.
BEGIN;
SET statement_timeout = 0;
SET lock_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SET check_function_bodies = false;
SET client_min_messages = warning;
SET row_security = off;
SELECT pg_catalog.set_config('search_path', '', false);

CREATE TABLE public.categorias (
    id_categoria bigint NOT NULL,
    nombre character varying(100) NOT NULL
);

ALTER TABLE public.categorias ALTER COLUMN id_categoria ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.categorias_id_categoria_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

CREATE TABLE public.comparaciones (
    id_comparacion bigint NOT NULL,
    nombre character varying(150) NOT NULL,
    tipo_productos character varying(100),
    id_usuario bigint NOT NULL,
    fecha_creacion timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    estado character varying(20) DEFAULT 'borrador'::character varying NOT NULL,
    id_proveedor_recomendado bigint,
    costo_proveedor_recomendado numeric(14,2),
    costo_compra_combinada numeric(14,2),
    costo_referencia numeric(14,2),
    ahorro_estimado numeric(14,2),
    justificacion text,
    proveedor_recomendado_nombre character varying(255),
    CONSTRAINT ck_comparaciones_costo_combinado CHECK ((costo_compra_combinada >= (0)::numeric)),
    CONSTRAINT ck_comparaciones_costo_proveedor CHECK ((costo_proveedor_recomendado >= (0)::numeric)),
    CONSTRAINT ck_comparaciones_costo_referencia CHECK ((costo_referencia >= (0)::numeric)),
    CONSTRAINT ck_comparaciones_estado CHECK (((estado)::text = ANY ((ARRAY['borrador'::character varying, 'completada'::character varying])::text[])))
);

ALTER TABLE public.comparaciones ALTER COLUMN id_comparacion ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.comparaciones_id_comparacion_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

CREATE TABLE public.cotizaciones (
    id_cotizacion bigint NOT NULL,
    id_proveedor bigint NOT NULL,
    id_importacion bigint NOT NULL,
    estado character varying(20) DEFAULT 'vigente'::character varying NOT NULL,
    CONSTRAINT ck_cotizaciones_estado CHECK (((estado)::text = ANY ((ARRAY['vigente'::character varying, 'reemplazada'::character varying])::text[])))
);

ALTER TABLE public.cotizaciones ALTER COLUMN id_cotizacion ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.cotizaciones_id_cotizacion_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

CREATE TABLE public.detalle_comparacion (
    id_detalle_comparacion bigint NOT NULL,
    id_comparacion bigint NOT NULL,
    id_detalle_cotizacion bigint NOT NULL,
    cantidad_requerida integer NOT NULL,
    precio_evaluado numeric(12,2),
    costo_total_linea numeric(14,2),
    oferta_valida boolean DEFAULT true NOT NULL,
    seleccionado_combinada boolean DEFAULT false NOT NULL,
    observacion text,
    proveedor_nombre character varying(255),
    producto_codigo character varying(30),
    producto_nombre character varying(150),
    categoria_nombre character varying(100),
    CONSTRAINT ck_detalle_comparacion_cantidad CHECK ((cantidad_requerida > 0)),
    CONSTRAINT ck_detalle_comparacion_precio CHECK ((precio_evaluado >= (0)::numeric)),
    CONSTRAINT ck_detalle_comparacion_seleccion CHECK (((NOT seleccionado_combinada) OR oferta_valida)),
    CONSTRAINT ck_detalle_comparacion_total CHECK ((costo_total_linea >= (0)::numeric))
);

ALTER TABLE public.detalle_comparacion ALTER COLUMN id_detalle_comparacion ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.detalle_comparacion_id_detalle_comparacion_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

CREATE TABLE public.detalle_cotizacion (
    id_detalle_cotizacion bigint NOT NULL,
    id_cotizacion bigint NOT NULL,
    id_producto bigint NOT NULL,
    precio_unitario numeric(12,2) NOT NULL,
    stock_disponible integer NOT NULL,
    compra_minima integer NOT NULL,
    descuento_desde integer,
    descuento_porcentaje numeric(5,4) DEFAULT 0 NOT NULL,
    entrega_dias integer NOT NULL,
    CONSTRAINT ck_detalle_cotizacion_compra_minima CHECK ((compra_minima > 0)),
    CONSTRAINT ck_detalle_cotizacion_descuento_desde CHECK (((descuento_desde IS NULL) OR (descuento_desde > 0))),
    CONSTRAINT ck_detalle_cotizacion_descuento_porcentaje CHECK (((descuento_porcentaje >= (0)::numeric) AND (descuento_porcentaje <= (1)::numeric))),
    CONSTRAINT ck_detalle_cotizacion_entrega CHECK ((entrega_dias >= 0)),
    CONSTRAINT ck_detalle_cotizacion_precio CHECK ((precio_unitario >= (0)::numeric)),
    CONSTRAINT ck_detalle_cotizacion_stock CHECK ((stock_disponible >= 0))
);

ALTER TABLE public.detalle_cotizacion ALTER COLUMN id_detalle_cotizacion ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.detalle_cotizacion_id_detalle_cotizacion_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

CREATE TABLE public.detalle_ingreso_inventario (
    id_detalle_ingreso bigint NOT NULL,
    id_ingreso bigint NOT NULL,
    numero_fila_excel integer NOT NULL,
    id_producto bigint NOT NULL,
    cantidad integer CONSTRAINT detalle_ingreso_inventario_cantidad_ingresada_not_null NOT NULL,
    precio_compra numeric(12,2) NOT NULL,
    precio_venta numeric(12,2) CONSTRAINT detalle_ingreso_inventario_precio_venta_archivo_not_null NOT NULL,
    fecha_ingreso date NOT NULL,
    stock_minimo integer DEFAULT 0 NOT NULL,
    unidad_medida character varying(30),
    CONSTRAINT ck_detalle_ingreso_cantidad CHECK ((cantidad > 0)),
    CONSTRAINT ck_detalle_ingreso_fila CHECK ((numero_fila_excel > 0)),
    CONSTRAINT ck_detalle_ingreso_fila_excel CHECK ((numero_fila_excel >= 2)),
    CONSTRAINT ck_detalle_ingreso_precio_compra CHECK ((precio_compra > (0)::numeric)),
    CONSTRAINT ck_detalle_ingreso_precio_venta CHECK ((precio_venta > (0)::numeric)),
    CONSTRAINT ck_detalle_ingreso_stock_minimo CHECK ((stock_minimo >= 0))
);

ALTER TABLE public.detalle_ingreso_inventario ALTER COLUMN id_detalle_ingreso ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.detalle_ingreso_inventario_id_detalle_ingreso_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

CREATE TABLE public.detalle_venta (
    id_detalle bigint NOT NULL,
    id_venta bigint NOT NULL,
    numero_linea integer NOT NULL,
    id_producto bigint,
    cantidad integer NOT NULL,
    precio_unitario numeric(12,2) NOT NULL,
    descuento numeric(12,2) DEFAULT 0 NOT NULL,
    importe numeric(14,2) GENERATED ALWAYS AS ((((cantidad)::numeric * precio_unitario) - descuento)) STORED,
    producto_codigo character varying(30) NOT NULL,
    resolucion_estado character varying(20) DEFAULT 'pendiente'::character varying NOT NULL,
    resuelto_en timestamp with time zone,
    CONSTRAINT ck_detalle_venta_cantidad CHECK ((cantidad > 0)),
    CONSTRAINT ck_detalle_venta_descuento CHECK (((descuento >= (0)::numeric) AND (descuento <= ((cantidad)::numeric * precio_unitario)))),
    CONSTRAINT ck_detalle_venta_linea CHECK ((numero_linea > 0)),
    CONSTRAINT ck_detalle_venta_precio CHECK ((precio_unitario >= (0)::numeric)),
    CONSTRAINT ck_detalle_venta_producto_identidad CHECK (((btrim((producto_codigo)::text) <> ''::text) OR (id_producto IS NOT NULL))),
    CONSTRAINT ck_detalle_venta_resolucion_coherente CHECK (((((resolucion_estado)::text = 'resuelto'::text) AND (id_producto IS NOT NULL)) OR (((resolucion_estado)::text = ANY ((ARRAY['pendiente'::character varying, 'no_encontrado'::character varying])::text[])) AND (id_producto IS NULL)))),
    CONSTRAINT ck_detalle_venta_resolucion_estado CHECK (((resolucion_estado)::text = ANY ((ARRAY['pendiente'::character varying, 'resuelto'::character varying, 'no_encontrado'::character varying])::text[])))
);

ALTER TABLE public.detalle_venta ALTER COLUMN id_detalle ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.detalle_venta_id_detalle_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

CREATE TABLE public.errores_importacion (
    id_error bigint NOT NULL,
    id_importacion bigint NOT NULL,
    numero_fila integer NOT NULL,
    campo character varying(100),
    valor_original text,
    problema text NOT NULL,
    grave boolean DEFAULT true NOT NULL,
    CONSTRAINT ck_errores_importacion_fila CHECK ((numero_fila > 0))
);

ALTER TABLE public.errores_importacion ALTER COLUMN id_error ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.errores_importacion_id_error_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

CREATE TABLE public.importaciones (
    id_importacion bigint NOT NULL,
    id_usuario bigint NOT NULL,
    nombre_archivo character varying(255) NOT NULL,
    hash_archivo character varying(64) NOT NULL,
    fecha_importacion timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    registros_totales integer DEFAULT 0 NOT NULL,
    registros_validos integer DEFAULT 0 NOT NULL,
    registros_rechazados integer DEFAULT 0 NOT NULL,
    estado character varying(20) DEFAULT 'pendiente'::character varying NOT NULL,
    comparacion_eliminada boolean DEFAULT false NOT NULL,
    ingreso_eliminado boolean DEFAULT false NOT NULL,
    ventas_eliminada boolean DEFAULT false NOT NULL,
    observacion text,
    CONSTRAINT ck_importaciones_completada CHECK ((((estado)::text <> 'completada'::text) OR ((registros_validos + registros_rechazados) = registros_totales))),
    CONSTRAINT ck_importaciones_conteos CHECK (((registros_totales >= 0) AND (registros_validos >= 0) AND (registros_rechazados >= 0) AND ((registros_validos + registros_rechazados) <= registros_totales))),
    CONSTRAINT ck_importaciones_estado CHECK (((estado)::text = ANY ((ARRAY['pendiente'::character varying, 'validado'::character varying, 'con_errores'::character varying, 'procesando'::character varying, 'completada'::character varying, 'fallida'::character varying])::text[])))
);

ALTER TABLE public.importaciones ALTER COLUMN id_importacion ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.importaciones_id_importacion_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

CREATE TABLE public.ingresos_inventario (
    id_ingreso bigint NOT NULL,
    id_importacion bigint NOT NULL,
    id_proveedor bigint NOT NULL,
    id_comparacion bigint,
    fecha_registro timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    fecha_ingreso date NOT NULL,
    numero_productos integer DEFAULT 0 NOT NULL,
    total_unidades integer DEFAULT 0 NOT NULL,
    observacion text,
    creado_en timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT ck_ingresos_inventario_numero_productos CHECK ((numero_productos >= 0)),
    CONSTRAINT ck_ingresos_inventario_total_unidades CHECK ((total_unidades >= 0))
);

ALTER TABLE public.ingresos_inventario ALTER COLUMN id_ingreso ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.ingresos_inventario_id_ingreso_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

CREATE TABLE public.modelos_demanda (
    id_modelo bigint NOT NULL,
    nombre character varying(100) NOT NULL,
    algoritmo character varying(100) NOT NULL,
    version character varying(50) NOT NULL,
    fecha_entrenamiento timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    datos_desde date NOT NULL,
    datos_hasta date NOT NULL,
    parametros jsonb DEFAULT '{}'::jsonb NOT NULL,
    metricas_evaluacion jsonb DEFAULT '{}'::jsonb NOT NULL,
    CONSTRAINT ck_modelos_demanda_fechas CHECK ((datos_hasta >= datos_desde)),
    CONSTRAINT ck_modelos_demanda_metricas CHECK ((jsonb_typeof(metricas_evaluacion) = 'object'::text)),
    CONSTRAINT ck_modelos_demanda_parametros CHECK ((jsonb_typeof(parametros) = 'object'::text))
);

ALTER TABLE public.modelos_demanda ALTER COLUMN id_modelo ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.modelos_demanda_id_modelo_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

CREATE TABLE public.planes_abastecimiento (
    id_plan bigint NOT NULL,
    id_usuario bigint NOT NULL,
    id_prediccion bigint NOT NULL,
    fecha_planificacion timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    fecha_referencia_existencias date,
    existencias_disponibles integer,
    unidades_pendientes integer,
    plazo_entrega_dias integer,
    cantidad_sugerida integer,
    criterio_calculo text,
    estado character varying(20) DEFAULT 'borrador'::character varying NOT NULL,
    CONSTRAINT ck_planes_abastecimiento_aprobacion CHECK ((((estado)::text <> 'aprobado'::text) OR (cantidad_sugerida IS NOT NULL))),
    CONSTRAINT ck_planes_abastecimiento_cantidad CHECK ((cantidad_sugerida >= 0)),
    CONSTRAINT ck_planes_abastecimiento_datos CHECK (((cantidad_sugerida IS NULL) OR ((fecha_referencia_existencias IS NOT NULL) AND (existencias_disponibles IS NOT NULL) AND (unidades_pendientes IS NOT NULL) AND (plazo_entrega_dias IS NOT NULL) AND (criterio_calculo IS NOT NULL) AND (length(TRIM(BOTH FROM criterio_calculo)) > 0)))),
    CONSTRAINT ck_planes_abastecimiento_estado CHECK (((estado)::text = ANY ((ARRAY['borrador'::character varying, 'revisado'::character varying, 'aprobado'::character varying])::text[]))),
    CONSTRAINT ck_planes_abastecimiento_existencias CHECK ((existencias_disponibles >= 0)),
    CONSTRAINT ck_planes_abastecimiento_pendientes CHECK ((unidades_pendientes >= 0)),
    CONSTRAINT ck_planes_abastecimiento_plazo CHECK ((plazo_entrega_dias >= 0))
);

ALTER TABLE public.planes_abastecimiento ALTER COLUMN id_plan ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.planes_abastecimiento_id_plan_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

CREATE TABLE public.predicciones_demanda (
    id_prediccion bigint NOT NULL,
    id_producto bigint NOT NULL,
    id_modelo bigint NOT NULL,
    periodo_inicio date NOT NULL,
    periodo_fin date NOT NULL,
    cantidad_estimada numeric(12,2) NOT NULL,
    fecha_generacion timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT ck_predicciones_demanda_cantidad CHECK ((cantidad_estimada >= (0)::numeric)),
    CONSTRAINT ck_predicciones_demanda_periodo CHECK ((periodo_fin >= periodo_inicio))
);

ALTER TABLE public.predicciones_demanda ALTER COLUMN id_prediccion ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.predicciones_demanda_id_prediccion_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

CREATE TABLE public.productos (
    id_producto bigint NOT NULL,
    codigo character varying(30) NOT NULL,
    nombre character varying(150) NOT NULL,
    id_categoria bigint NOT NULL,
    activo boolean DEFAULT true NOT NULL,
    marca character varying(100),
    presentacion character varying(100),
    unidad_medida character varying(30),
    stock_minimo integer DEFAULT 0 NOT NULL,
    precio_venta_actual numeric(12,2) DEFAULT 0 NOT NULL,
    fecha_ultimo_precio_venta date,
    fecha_ultimo_stock_minimo date,
    CONSTRAINT ck_productos_precio_venta CHECK ((precio_venta_actual >= (0)::numeric)),
    CONSTRAINT ck_productos_precio_venta_actual_inventario CHECK ((precio_venta_actual >= (0)::numeric)),
    CONSTRAINT ck_productos_stock_minimo CHECK ((stock_minimo >= 0)),
    CONSTRAINT ck_productos_stock_minimo_inventario CHECK ((stock_minimo >= 0))
);

ALTER TABLE public.productos ALTER COLUMN id_producto ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.productos_id_producto_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

CREATE TABLE public.proveedores (
    id_proveedor bigint NOT NULL,
    nombre character varying(150) NOT NULL,
    activo boolean DEFAULT true NOT NULL
);

ALTER TABLE public.proveedores ALTER COLUMN id_proveedor ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.proveedores_id_proveedor_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

CREATE TABLE public.radar_busquedas (
    id_busqueda bigint NOT NULL,
    resultado jsonb NOT NULL,
    creado_por bigint NOT NULL,
    guardado_en timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT radar_busquedas_resultado_check CHECK ((jsonb_typeof(resultado) = 'object'::text))
);

ALTER TABLE public.radar_busquedas ALTER COLUMN id_busqueda ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.radar_busquedas_id_busqueda_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

CREATE TABLE public.radar_descubrimientos (
    id_descubrimiento bigint NOT NULL,
    termino character varying(200) NOT NULL,
    pais character(2) NOT NULL,
    publicado timestamp with time zone NOT NULL,
    trafico character varying(50) DEFAULT ''::character varying NOT NULL,
    url text NOT NULL,
    feed_url text NOT NULL,
    noticias jsonb DEFAULT '[]'::jsonb NOT NULL,
    consultado_en timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT radar_descubrimientos_noticias_check CHECK ((jsonb_typeof(noticias) = 'array'::text)),
    CONSTRAINT radar_descubrimientos_pais_check CHECK ((pais = ANY (ARRAY['PE'::bpchar, 'US'::bpchar, 'MX'::bpchar, 'CL'::bpchar, 'CO'::bpchar, 'BR'::bpchar])))
);

ALTER TABLE public.radar_descubrimientos ALTER COLUMN id_descubrimiento ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.radar_descubrimientos_id_descubrimiento_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

CREATE TABLE public.radar_evidencias (
    id_evidencia bigint NOT NULL,
    id_tema bigint NOT NULL,
    pais character(2) NOT NULL,
    url text NOT NULL,
    observado_el date NOT NULL,
    nota text NOT NULL,
    fuente character varying(30) DEFAULT 'tiktok_manual'::character varying NOT NULL,
    registrado_por bigint NOT NULL,
    registrado_en timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT radar_evidencias_fuente_check CHECK (((fuente)::text = 'tiktok_manual'::text)),
    CONSTRAINT radar_evidencias_nota_check CHECK (((length(TRIM(BOTH FROM nota)) >= 1) AND (length(TRIM(BOTH FROM nota)) <= 2000))),
    CONSTRAINT radar_evidencias_pais_check CHECK ((pais = ANY (ARRAY['PE'::bpchar, 'US'::bpchar, 'MX'::bpchar, 'CL'::bpchar, 'CO'::bpchar, 'BR'::bpchar])))
);

ALTER TABLE public.radar_evidencias ALTER COLUMN id_evidencia ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.radar_evidencias_id_evidencia_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

CREATE TABLE public.radar_lotes (
    id_lote bigint NOT NULL,
    huella character(64) NOT NULL,
    origen character varying(40) NOT NULL,
    archivo text,
    sha256 character(64),
    metadata jsonb NOT NULL,
    creado_por bigint NOT NULL,
    creado_en timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT radar_lotes_metadata_check CHECK ((jsonb_typeof(metadata) = 'object'::text))
);

ALTER TABLE public.radar_lotes ALTER COLUMN id_lote ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.radar_lotes_id_lote_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

CREATE TABLE public.radar_senales (
    id_senal bigint NOT NULL,
    id_lote bigint NOT NULL,
    clave_serie character(64) NOT NULL,
    termino character varying(200) NOT NULL,
    pais character(2),
    observado_en timestamp with time zone NOT NULL,
    valor double precision,
    datos jsonb NOT NULL,
    CONSTRAINT radar_senales_datos_check CHECK ((jsonb_typeof(datos) = 'object'::text))
);

ALTER TABLE public.radar_senales ALTER COLUMN id_senal ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.radar_senales_id_senal_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

CREATE TABLE public.radar_series (
    id_serie bigint NOT NULL,
    id_tema bigint NOT NULL,
    pais character(2) NOT NULL,
    fuente character varying(30) DEFAULT 'google_trends_csv'::character varying NOT NULL,
    granularidad character varying(10) NOT NULL,
    puntos jsonb NOT NULL,
    desde date NOT NULL,
    hasta date NOT NULL,
    archivo character varying(255) NOT NULL,
    huella character(64) NOT NULL,
    ultimo_parcial boolean NOT NULL,
    url text NOT NULL,
    importado_por bigint NOT NULL,
    importado_en timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT radar_series_check CHECK ((hasta >= desde)),
    CONSTRAINT radar_series_fuente_check CHECK (((fuente)::text = 'google_trends_csv'::text)),
    CONSTRAINT radar_series_granularidad_check CHECK (((granularidad)::text = ANY ((ARRAY['dia'::character varying, 'semana'::character varying, 'mes'::character varying])::text[]))),
    CONSTRAINT radar_series_pais_check CHECK ((pais = ANY (ARRAY['PE'::bpchar, 'US'::bpchar, 'MX'::bpchar, 'CL'::bpchar, 'CO'::bpchar, 'BR'::bpchar]))),
    CONSTRAINT radar_series_puntos_check CHECK (((jsonb_typeof(puntos) = 'array'::text) AND ((jsonb_array_length(puntos) >= 2) AND (jsonb_array_length(puntos) <= 2000))))
);

ALTER TABLE public.radar_series ALTER COLUMN id_serie ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.radar_series_id_serie_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

CREATE TABLE public.radar_temas (
    id_tema bigint NOT NULL,
    termino character varying(200) NOT NULL,
    clave character varying(200) NOT NULL,
    id_categoria bigint,
    id_producto bigint,
    imagen_path text,
    creado_por bigint NOT NULL,
    creado_en timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT radar_temas_termino_check CHECK ((length(TRIM(BOTH FROM termino)) > 0))
);

ALTER TABLE public.radar_temas ALTER COLUMN id_tema ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.radar_temas_id_tema_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

CREATE TABLE public.recuperaciones_password (
    id_solicitud uuid NOT NULL,
    id_usuario bigint NOT NULL,
    canal character varying(10) NOT NULL,
    destino character varying(254) NOT NULL,
    token_hash character(64) NOT NULL,
    codigo_hash character(64),
    password_firma character(64) NOT NULL,
    estado character varying(20) DEFAULT 'pendiente'::character varying NOT NULL,
    intentos smallint DEFAULT 0 NOT NULL,
    solicitado_en timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    codigo_caduca_en timestamp with time zone DEFAULT (CURRENT_TIMESTAMP + '03:00:00'::interval) NOT NULL,
    caduca_en timestamp with time zone DEFAULT (CURRENT_TIMESTAMP + '03:00:00'::interval) NOT NULL,
    verificado_en timestamp with time zone,
    id_administrador bigint,
    resuelto_en timestamp with time zone,
    aprobacion_caduca_en timestamp with time zone,
    cambiado_en timestamp with time zone,
    envio_error character varying(40),
    envio_intentado_en timestamp with time zone,
    envio_intentos smallint DEFAULT 0 NOT NULL,
    CONSTRAINT ck_recuperacion_aprobacion CHECK ((((estado)::text <> ALL ((ARRAY['aprobada'::character varying, 'completada'::character varying])::text[])) OR ((verificado_en IS NOT NULL) AND (id_administrador IS NOT NULL) AND (resuelto_en IS NOT NULL) AND (aprobacion_caduca_en IS NOT NULL)))),
    CONSTRAINT ck_recuperacion_autorizacion_codigo CHECK ((((estado)::text <> ALL ((ARRAY['enviando'::character varying, 'codigo_enviado'::character varying])::text[])) OR ((id_administrador IS NOT NULL) AND (resuelto_en IS NOT NULL) AND (aprobacion_caduca_en IS NOT NULL)))),
    CONSTRAINT ck_recuperacion_envio_intentos CHECK (((envio_intentos >= 0) AND (envio_intentos <= 3))),
    CONSTRAINT ck_recuperacion_otro_administrador CHECK (((id_administrador IS NULL) OR (id_administrador <> id_usuario))),
    CONSTRAINT recuperaciones_password_canal_check CHECK (((canal)::text = ANY ((ARRAY['correo'::character varying, 'whatsapp'::character varying])::text[]))),
    CONSTRAINT recuperaciones_password_estado_check CHECK (((estado)::text = ANY ((ARRAY['enviando'::character varying, 'codigo_enviado'::character varying, 'pendiente'::character varying, 'aprobada'::character varying, 'rechazada'::character varying, 'completada'::character varying, 'expirada'::character varying, 'bloqueada'::character varying, 'envio_fallido'::character varying, 'cancelada'::character varying])::text[]))),
    CONSTRAINT recuperaciones_password_intentos_check CHECK (((intentos >= 0) AND (intentos <= 5)))
);

CREATE TABLE public.ventas (
    id_venta bigint NOT NULL,
    ticket character varying(50) NOT NULL,
    fecha date NOT NULL,
    hora time without time zone NOT NULL,
    metodo_pago character varying(50) NOT NULL,
    id_importacion bigint NOT NULL,
    caja character varying(30) NOT NULL,
    cajero character varying(100) NOT NULL
);

CREATE VIEW public.totales_ventas AS
 SELECT v.id_venta,
    v.ticket,
    v.fecha,
    v.hora,
    v.metodo_pago,
    sum(d.importe) AS total
   FROM (public.ventas v
     JOIN public.detalle_venta d ON ((d.id_venta = v.id_venta)))
  GROUP BY v.id_venta, v.ticket, v.fecha, v.hora, v.metodo_pago;

CREATE TABLE public.usuarios (
    id_usuario bigint NOT NULL,
    usuario character varying(100) NOT NULL,
    password_hash text NOT NULL,
    rol character varying(20) NOT NULL,
    activo boolean DEFAULT true NOT NULL,
    ultimo_acceso timestamp with time zone,
    fecha_creacion timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    correo character varying(254),
    telefono character varying(16),
    correo_verificado_en timestamp with time zone,
    telefono_verificado_en timestamp with time zone,
    foto_perfil character varying(500),
    debe_cambiar_password boolean DEFAULT false NOT NULL,
    CONSTRAINT ck_usuarios_contacto_verificado CHECK ((((correo_verificado_en IS NULL) OR (correo IS NOT NULL)) AND ((telefono_verificado_en IS NULL) OR (telefono IS NOT NULL)))),
    CONSTRAINT ck_usuarios_correo CHECK (((correo IS NULL) OR (((correo)::text = lower(btrim((correo)::text))) AND ((correo)::text ~ '^[^[:space:]@]+@[^[:space:]@]+\.[^[:space:]@]+$'::text)))),
    CONSTRAINT ck_usuarios_rol CHECK (((rol)::text = ANY ((ARRAY['administrador'::character varying, 'gerente'::character varying, 'trabajador'::character varying, 'gerente_comercial'::character varying, 'logistica'::character varying, 'almacen'::character varying, 'caja'::character varying])::text[]))),
    CONSTRAINT ck_usuarios_telefono CHECK (((telefono IS NULL) OR ((telefono)::text ~ '^\+[1-9][0-9]{7,14}$'::text)))
);

ALTER TABLE public.usuarios ALTER COLUMN id_usuario ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.usuarios_id_usuario_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

ALTER TABLE public.ventas ALTER COLUMN id_venta ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.ventas_id_venta_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);

-- Datos: usuarios (8 registros)
INSERT INTO public.usuarios (id_usuario, usuario, password_hash, rol, activo, ultimo_acceso, fecha_creacion, correo, telefono, correo_verificado_en, telefono_verificado_en, foto_perfil, debe_cambiar_password) OVERRIDING SYSTEM VALUE VALUES ('2', 'pamela', '$argon2id$v=19$m=65536,t=3,p=4$P1yG4VWz81id0j47U5+TCw$wGWE0ird20PnvTehTNF+28Mpzq/DDxRnJZEwpXqR3Go', 'administrador', 'f', '2026-11-23 11:26:02.155321-05', '2026-11-10 13:45:45.757598-05', 'pame@gmail.com', '+51999999903', NULL, NULL, NULL, 'f');
INSERT INTO public.usuarios (id_usuario, usuario, password_hash, rol, activo, ultimo_acceso, fecha_creacion, correo, telefono, correo_verificado_en, telefono_verificado_en, foto_perfil, debe_cambiar_password) OVERRIDING SYSTEM VALUE VALUES ('1', 'margiory', '$argon2id$v=19$m=65536,t=3,p=4$ykH4XrdvHkN9oobfBiQlGw$ibtSlDM2MK/8VyyluphG12szLx0gw4GKYt6xbeqntrE', 'administrador', 't', '2026-11-24 13:52:16.641693-05', '2026-11-10 11:37:42.097343-05', 'margiory@gmail.com', '+51999999902', NULL, NULL, 'assets/perfiles/ba76101b037d44c4a9c9b4c85ad930f1.jpg', 'f');
INSERT INTO public.usuarios (id_usuario, usuario, password_hash, rol, activo, ultimo_acceso, fecha_creacion, correo, telefono, correo_verificado_en, telefono_verificado_en, foto_perfil, debe_cambiar_password) OVERRIDING SYSTEM VALUE VALUES ('9', 'Liam', '$argon2id$v=19$m=65536,t=3,p=4$krniVFr2l9I/KZxB5hUijg$vKc8M0iHugB6xHC0WUCvzxkWumPYuCAXEuMj6/N4rjU', 'gerente_comercial', 't', '2026-11-24 12:21:19.052538-05', '2026-11-24 12:20:22.996569-05', 'liam@gmail.com', '+5199999905', NULL, NULL, NULL, 'f');
INSERT INTO public.usuarios (id_usuario, usuario, password_hash, rol, activo, ultimo_acceso, fecha_creacion, correo, telefono, correo_verificado_en, telefono_verificado_en, foto_perfil, debe_cambiar_password) OVERRIDING SYSTEM VALUE VALUES ('8', 'angelo', '$argon2id$v=19$m=65536,t=3,p=4$r9qcDP7iIenD9orUDYXDbg$g/B08oOYnITC2m6qx3Fo9ptm+gr71xnad3pNwjs9Okg', 'logistica', 't', '2026-11-24 14:25:31.520648-05', '2026-11-24 10:53:00.48817-05', 'angelo@gmail.com', '+51900000005', NULL, NULL, NULL, 'f');
INSERT INTO public.usuarios (id_usuario, usuario, password_hash, rol, activo, ultimo_acceso, fecha_creacion, correo, telefono, correo_verificado_en, telefono_verificado_en, foto_perfil, debe_cambiar_password) OVERRIDING SYSTEM VALUE VALUES ('7', 'angel', '$argon2id$v=19$m=65536,t=3,p=4$ngSgcvWwJrapy4BM+hKfEA$Z+mD1onHe149AV9Se2y40UMG9SeDUWmqXoez7IB3al4', 'caja', 't', '2026-11-29 13:30:29.285283-05', '2026-11-24 10:53:00.48817-05', 'angel@gmail.com', '+51900000004', NULL, NULL, NULL, 'f');
INSERT INTO public.usuarios (id_usuario, usuario, password_hash, rol, activo, ultimo_acceso, fecha_creacion, correo, telefono, correo_verificado_en, telefono_verificado_en, foto_perfil, debe_cambiar_password) OVERRIDING SYSTEM VALUE VALUES ('6', 'andrea', '$argon2id$v=19$m=65536,t=3,p=4$0IoBSxW7DnC6FktUUl85Tw$D8+JP+p9/0jPywJAOnXm3eK49KcXkZ4PL93APOUJTtk', 'gerente_comercial', 't', '2026-11-29 13:30:53.965996-05', '2026-11-24 10:53:00.48817-05', 'andrea@gmail.com', '+51900000003', NULL, NULL, 'assets/perfiles/c04bc9303c7248be98259fe5dc822594.jpg', 'f');
INSERT INTO public.usuarios (id_usuario, usuario, password_hash, rol, activo, ultimo_acceso, fecha_creacion, correo, telefono, correo_verificado_en, telefono_verificado_en, foto_perfil, debe_cambiar_password) OVERRIDING SYSTEM VALUE VALUES ('5', 'antoni', '$argon2id$v=19$m=65536,t=3,p=4$rrx0nT50AeP6CAjPo2iuxQ$CHGVg4EA0z59jGi6IgUhyu1tUJONXY99XzQNwzI8Eu4', 'almacen', 't', '2026-11-29 13:31:17.351071-05', '2026-11-24 10:53:00.48817-05', 'antoni@gmail.com', '+51900000002', NULL, NULL, 'assets/perfiles/ee6419b5bc824300b9c55f086d8af152.jpg', 'f');
INSERT INTO public.usuarios (id_usuario, usuario, password_hash, rol, activo, ultimo_acceso, fecha_creacion, correo, telefono, correo_verificado_en, telefono_verificado_en, foto_perfil, debe_cambiar_password) OVERRIDING SYSTEM VALUE VALUES ('3', 'pame', '$argon2id$v=19$m=65536,t=3,p=4$TH4ln6LaU2w7MZp2CX/dhg$o7DKWQz7JT+vy/JbjADExGmoRVAlWz7AvHMf2KZ2hWk', 'administrador', 't', '2026-12-01 12:15:48.496093-05', '2026-11-24 10:53:00.48817-05', 'pameladiazmunayco@gmail.com', '+51977419841', NULL, NULL, 'assets/perfiles/da8e4a02dc2c4af1814f20b996ddf588.jpg', 'f');

-- Datos: recuperaciones_password (1 registros)
INSERT INTO public.recuperaciones_password (id_solicitud, id_usuario, canal, destino, token_hash, codigo_hash, password_firma, estado, intentos, solicitado_en, codigo_caduca_en, caduca_en, verificado_en, id_administrador, resuelto_en, aprobacion_caduca_en, cambiado_en, envio_error, envio_intentado_en, envio_intentos) VALUES ('4ceef6fe-0ec3-4366-b1dc-9bb250cb7e45', '2', 'correo', '', '5627645e6869df4afd20d7acd00e16d7b390b4ca601a21b002cd7f6ddcf48598', NULL, 'bc867d7627fc881696274301f8ad631a22e16c5025a7798699c79a095b306f16', 'expirada', '0', '2026-11-23 11:24:02.301386-05', '2026-11-23 14:24:02.301386-05', '2026-11-23 14:24:02.301386-05', NULL, NULL, NULL, NULL, NULL, NULL, NULL, '0');

SELECT pg_catalog.setval('public.categorias_id_categoria_seq', 1, false);

SELECT pg_catalog.setval('public.comparaciones_id_comparacion_seq', 1, false);

SELECT pg_catalog.setval('public.cotizaciones_id_cotizacion_seq', 1, false);

SELECT pg_catalog.setval('public.detalle_comparacion_id_detalle_comparacion_seq', 1, false);

SELECT pg_catalog.setval('public.detalle_cotizacion_id_detalle_cotizacion_seq', 1, false);

SELECT pg_catalog.setval('public.detalle_ingreso_inventario_id_detalle_ingreso_seq', 1, false);

SELECT pg_catalog.setval('public.detalle_venta_id_detalle_seq', 1, false);

SELECT pg_catalog.setval('public.errores_importacion_id_error_seq', 1, false);

SELECT pg_catalog.setval('public.importaciones_id_importacion_seq', 1, false);

SELECT pg_catalog.setval('public.ingresos_inventario_id_ingreso_seq', 1, false);

SELECT pg_catalog.setval('public.modelos_demanda_id_modelo_seq', 1, false);

SELECT pg_catalog.setval('public.planes_abastecimiento_id_plan_seq', 1, false);

SELECT pg_catalog.setval('public.predicciones_demanda_id_prediccion_seq', 1, false);

SELECT pg_catalog.setval('public.productos_id_producto_seq', 1, false);

SELECT pg_catalog.setval('public.proveedores_id_proveedor_seq', 1, false);

SELECT pg_catalog.setval('public.radar_busquedas_id_busqueda_seq', 1, false);

SELECT pg_catalog.setval('public.radar_descubrimientos_id_descubrimiento_seq', 1, false);

SELECT pg_catalog.setval('public.radar_evidencias_id_evidencia_seq', 1, false);

SELECT pg_catalog.setval('public.radar_lotes_id_lote_seq', 1, false);

SELECT pg_catalog.setval('public.radar_senales_id_senal_seq', 1, false);

SELECT pg_catalog.setval('public.radar_series_id_serie_seq', 1, false);

SELECT pg_catalog.setval('public.radar_temas_id_tema_seq', 1, false);

SELECT pg_catalog.setval('public.usuarios_id_usuario_seq', 9, true);
SELECT pg_catalog.setval('public.ventas_id_venta_seq', 1, false);

ALTER TABLE ONLY public.comparaciones
    ADD CONSTRAINT comparaciones_pkey PRIMARY KEY (id_comparacion);

ALTER TABLE ONLY public.cotizaciones
    ADD CONSTRAINT cotizaciones_id_importacion_key UNIQUE (id_importacion);

ALTER TABLE ONLY public.cotizaciones
    ADD CONSTRAINT cotizaciones_pkey PRIMARY KEY (id_cotizacion);

ALTER TABLE ONLY public.detalle_comparacion
    ADD CONSTRAINT detalle_comparacion_pkey PRIMARY KEY (id_detalle_comparacion);

ALTER TABLE ONLY public.detalle_cotizacion
    ADD CONSTRAINT detalle_cotizacion_pkey PRIMARY KEY (id_detalle_cotizacion);

ALTER TABLE ONLY public.categorias
    ADD CONSTRAINT pk_categorias PRIMARY KEY (id_categoria);

ALTER TABLE ONLY public.detalle_ingreso_inventario
    ADD CONSTRAINT pk_detalle_ingreso_inventario PRIMARY KEY (id_detalle_ingreso);

ALTER TABLE ONLY public.detalle_venta
    ADD CONSTRAINT pk_detalle_venta PRIMARY KEY (id_detalle);

ALTER TABLE ONLY public.errores_importacion
    ADD CONSTRAINT pk_errores_importacion PRIMARY KEY (id_error);

ALTER TABLE ONLY public.importaciones
    ADD CONSTRAINT pk_importaciones PRIMARY KEY (id_importacion);

ALTER TABLE ONLY public.ingresos_inventario
    ADD CONSTRAINT pk_ingresos_inventario PRIMARY KEY (id_ingreso);

ALTER TABLE ONLY public.modelos_demanda
    ADD CONSTRAINT pk_modelos_demanda PRIMARY KEY (id_modelo);

ALTER TABLE ONLY public.planes_abastecimiento
    ADD CONSTRAINT pk_planes_abastecimiento PRIMARY KEY (id_plan);

ALTER TABLE ONLY public.predicciones_demanda
    ADD CONSTRAINT pk_predicciones_demanda PRIMARY KEY (id_prediccion);

ALTER TABLE ONLY public.productos
    ADD CONSTRAINT pk_productos PRIMARY KEY (id_producto);

ALTER TABLE ONLY public.usuarios
    ADD CONSTRAINT pk_usuarios PRIMARY KEY (id_usuario);

ALTER TABLE ONLY public.ventas
    ADD CONSTRAINT pk_ventas PRIMARY KEY (id_venta);

ALTER TABLE ONLY public.proveedores
    ADD CONSTRAINT proveedores_nombre_key UNIQUE (nombre);

ALTER TABLE ONLY public.proveedores
    ADD CONSTRAINT proveedores_pkey PRIMARY KEY (id_proveedor);

ALTER TABLE ONLY public.radar_busquedas
    ADD CONSTRAINT radar_busquedas_pkey PRIMARY KEY (id_busqueda);

ALTER TABLE ONLY public.radar_descubrimientos
    ADD CONSTRAINT radar_descubrimientos_pais_termino_publicado_key UNIQUE (pais, termino, publicado);

ALTER TABLE ONLY public.radar_descubrimientos
    ADD CONSTRAINT radar_descubrimientos_pkey PRIMARY KEY (id_descubrimiento);

ALTER TABLE ONLY public.radar_evidencias
    ADD CONSTRAINT radar_evidencias_id_tema_pais_url_observado_el_key UNIQUE (id_tema, pais, url, observado_el);

ALTER TABLE ONLY public.radar_evidencias
    ADD CONSTRAINT radar_evidencias_pkey PRIMARY KEY (id_evidencia);

ALTER TABLE ONLY public.radar_lotes
    ADD CONSTRAINT radar_lotes_huella_key UNIQUE (huella);

ALTER TABLE ONLY public.radar_lotes
    ADD CONSTRAINT radar_lotes_pkey PRIMARY KEY (id_lote);

ALTER TABLE ONLY public.radar_senales
    ADD CONSTRAINT radar_senales_id_lote_clave_serie_observado_en_key UNIQUE (id_lote, clave_serie, observado_en);

ALTER TABLE ONLY public.radar_senales
    ADD CONSTRAINT radar_senales_pkey PRIMARY KEY (id_senal);

ALTER TABLE ONLY public.radar_series
    ADD CONSTRAINT radar_series_id_tema_pais_huella_ultimo_parcial_key UNIQUE (id_tema, pais, huella, ultimo_parcial);

ALTER TABLE ONLY public.radar_series
    ADD CONSTRAINT radar_series_pkey PRIMARY KEY (id_serie);

ALTER TABLE ONLY public.radar_temas
    ADD CONSTRAINT radar_temas_clave_key UNIQUE (clave);

ALTER TABLE ONLY public.radar_temas
    ADD CONSTRAINT radar_temas_pkey PRIMARY KEY (id_tema);

ALTER TABLE ONLY public.recuperaciones_password
    ADD CONSTRAINT recuperaciones_password_pkey PRIMARY KEY (id_solicitud);

ALTER TABLE ONLY public.recuperaciones_password
    ADD CONSTRAINT recuperaciones_password_token_hash_key UNIQUE (token_hash);

ALTER TABLE ONLY public.categorias
    ADD CONSTRAINT uq_categorias_nombre UNIQUE (nombre);

ALTER TABLE ONLY public.detalle_comparacion
    ADD CONSTRAINT uq_detalle_comparacion_oferta UNIQUE (id_comparacion, id_detalle_cotizacion);

ALTER TABLE ONLY public.detalle_cotizacion
    ADD CONSTRAINT uq_detalle_cotizacion_producto UNIQUE (id_cotizacion, id_producto);

ALTER TABLE ONLY public.detalle_ingreso_inventario
    ADD CONSTRAINT uq_detalle_ingreso_fila UNIQUE (id_ingreso, numero_fila_excel);

ALTER TABLE ONLY public.detalle_ingreso_inventario
    ADD CONSTRAINT uq_detalle_ingreso_fila_excel UNIQUE (id_ingreso, numero_fila_excel);

ALTER TABLE ONLY public.detalle_venta
    ADD CONSTRAINT uq_detalle_venta_linea UNIQUE (id_venta, numero_linea);

ALTER TABLE ONLY public.ingresos_inventario
    ADD CONSTRAINT uq_ingresos_inventario_importacion UNIQUE (id_importacion);

ALTER TABLE ONLY public.modelos_demanda
    ADD CONSTRAINT uq_modelos_demanda_version UNIQUE (nombre, version);

ALTER TABLE ONLY public.productos
    ADD CONSTRAINT uq_productos_codigo UNIQUE (codigo);

ALTER TABLE ONLY public.usuarios
    ADD CONSTRAINT uq_usuarios_usuario UNIQUE (usuario);

ALTER TABLE ONLY public.ventas
    ADD CONSTRAINT uq_ventas_ticket UNIQUE (ticket);

CREATE INDEX idx_comparaciones_usuario ON public.comparaciones USING btree (id_usuario);

CREATE INDEX idx_cotizaciones_proveedor ON public.cotizaciones USING btree (id_proveedor);

CREATE INDEX idx_detalle_comparacion_oferta ON public.detalle_comparacion USING btree (id_detalle_cotizacion);

CREATE INDEX idx_detalle_cotizacion_producto ON public.detalle_cotizacion USING btree (id_producto);

CREATE INDEX idx_detalle_ingreso_fecha ON public.detalle_ingreso_inventario USING btree (fecha_ingreso);

CREATE INDEX idx_detalle_ingreso_inventario_fecha ON public.detalle_ingreso_inventario USING btree (fecha_ingreso DESC);

CREATE INDEX idx_detalle_ingreso_inventario_ingreso ON public.detalle_ingreso_inventario USING btree (id_ingreso);

CREATE INDEX idx_detalle_ingreso_inventario_producto ON public.detalle_ingreso_inventario USING btree (id_producto);

CREATE INDEX idx_detalle_ingreso_inventario_producto_fecha ON public.detalle_ingreso_inventario USING btree (id_producto, fecha_ingreso DESC);

CREATE INDEX idx_detalle_ingreso_producto ON public.detalle_ingreso_inventario USING btree (id_producto);

CREATE INDEX idx_detalle_venta_pendiente_resolucion ON public.detalle_venta USING btree (producto_codigo) WHERE (id_producto IS NULL);

CREATE INDEX idx_detalle_venta_producto ON public.detalle_venta USING btree (id_producto);

CREATE INDEX idx_detalle_venta_producto_codigo ON public.detalle_venta USING btree (producto_codigo);

CREATE INDEX idx_errores_importacion_archivo ON public.errores_importacion USING btree (id_importacion);

CREATE INDEX idx_importaciones_comparacion_pendiente ON public.importaciones USING btree (id_usuario) WHERE (comparacion_eliminada = false);

CREATE INDEX idx_importaciones_hash ON public.importaciones USING btree (hash_archivo);

CREATE INDEX idx_importaciones_ingreso_pendiente ON public.importaciones USING btree (id_usuario) WHERE (ingreso_eliminado = false);

CREATE INDEX idx_importaciones_usuario ON public.importaciones USING btree (id_usuario);

CREATE INDEX idx_importaciones_ventas_historial ON public.importaciones USING btree (id_usuario, fecha_importacion DESC) WHERE (((estado)::text = 'completada'::text) AND (ventas_eliminada = false));

CREATE INDEX idx_ingresos_inventario_comparacion ON public.ingresos_inventario USING btree (id_comparacion);

CREATE INDEX idx_ingresos_inventario_fecha ON public.ingresos_inventario USING btree (fecha_ingreso);

CREATE INDEX idx_ingresos_inventario_proveedor ON public.ingresos_inventario USING btree (id_proveedor);

CREATE INDEX idx_planes_prediccion ON public.planes_abastecimiento USING btree (id_prediccion);

CREATE INDEX idx_planes_usuario ON public.planes_abastecimiento USING btree (id_usuario);

CREATE INDEX idx_predicciones_modelo ON public.predicciones_demanda USING btree (id_modelo);

CREATE INDEX idx_predicciones_producto_periodo ON public.predicciones_demanda USING btree (id_producto, periodo_inicio, periodo_fin);

CREATE INDEX idx_productos_categoria ON public.productos USING btree (id_categoria);

CREATE INDEX idx_radar_descubrimientos_fecha ON public.radar_descubrimientos USING btree (consultado_en DESC);

CREATE INDEX idx_radar_senales_serie_fecha ON public.radar_senales USING btree (clave_serie, observado_en DESC, id_senal DESC);

CREATE INDEX idx_radar_series_tema_pais ON public.radar_series USING btree (id_tema, pais, hasta DESC, importado_en DESC);

CREATE INDEX idx_ventas_fecha ON public.ventas USING btree (fecha);

CREATE INDEX idx_ventas_importacion ON public.ventas USING btree (id_importacion);

CREATE INDEX ix_recuperacion_estado_fecha ON public.recuperaciones_password USING btree (estado, solicitado_en DESC);

CREATE INDEX ix_recuperacion_usuario_fecha ON public.recuperaciones_password USING btree (id_usuario, solicitado_en DESC);

CREATE UNIQUE INDEX uq_usuarios_correo ON public.usuarios USING btree (lower((correo)::text)) WHERE (correo IS NOT NULL);

CREATE UNIQUE INDEX uq_usuarios_telefono ON public.usuarios USING btree (telefono) WHERE (telefono IS NOT NULL);

ALTER TABLE ONLY public.comparaciones
    ADD CONSTRAINT fk_comparaciones_proveedor_recomendado FOREIGN KEY (id_proveedor_recomendado) REFERENCES public.proveedores(id_proveedor);

ALTER TABLE ONLY public.comparaciones
    ADD CONSTRAINT fk_comparaciones_usuario FOREIGN KEY (id_usuario) REFERENCES public.usuarios(id_usuario);

ALTER TABLE ONLY public.cotizaciones
    ADD CONSTRAINT fk_cotizaciones_importacion FOREIGN KEY (id_importacion) REFERENCES public.importaciones(id_importacion);

ALTER TABLE ONLY public.cotizaciones
    ADD CONSTRAINT fk_cotizaciones_proveedor FOREIGN KEY (id_proveedor) REFERENCES public.proveedores(id_proveedor);

ALTER TABLE ONLY public.detalle_comparacion
    ADD CONSTRAINT fk_detalle_comparacion_comparacion FOREIGN KEY (id_comparacion) REFERENCES public.comparaciones(id_comparacion);

ALTER TABLE ONLY public.detalle_comparacion
    ADD CONSTRAINT fk_detalle_comparacion_oferta FOREIGN KEY (id_detalle_cotizacion) REFERENCES public.detalle_cotizacion(id_detalle_cotizacion);

ALTER TABLE ONLY public.detalle_cotizacion
    ADD CONSTRAINT fk_detalle_cotizacion_cotizacion FOREIGN KEY (id_cotizacion) REFERENCES public.cotizaciones(id_cotizacion);

ALTER TABLE ONLY public.detalle_cotizacion
    ADD CONSTRAINT fk_detalle_cotizacion_producto FOREIGN KEY (id_producto) REFERENCES public.productos(id_producto);

ALTER TABLE ONLY public.detalle_ingreso_inventario
    ADD CONSTRAINT fk_detalle_ingreso_ingreso FOREIGN KEY (id_ingreso) REFERENCES public.ingresos_inventario(id_ingreso);

ALTER TABLE ONLY public.detalle_ingreso_inventario
    ADD CONSTRAINT fk_detalle_ingreso_producto FOREIGN KEY (id_producto) REFERENCES public.productos(id_producto);

ALTER TABLE ONLY public.detalle_venta
    ADD CONSTRAINT fk_detalle_venta_producto FOREIGN KEY (id_producto) REFERENCES public.productos(id_producto);

ALTER TABLE ONLY public.detalle_venta
    ADD CONSTRAINT fk_detalle_venta_venta FOREIGN KEY (id_venta) REFERENCES public.ventas(id_venta);

ALTER TABLE ONLY public.errores_importacion
    ADD CONSTRAINT fk_errores_importacion_importacion FOREIGN KEY (id_importacion) REFERENCES public.importaciones(id_importacion);

ALTER TABLE ONLY public.importaciones
    ADD CONSTRAINT fk_importaciones_usuario FOREIGN KEY (id_usuario) REFERENCES public.usuarios(id_usuario);

ALTER TABLE ONLY public.ingresos_inventario
    ADD CONSTRAINT fk_ingresos_inventario_comparacion FOREIGN KEY (id_comparacion) REFERENCES public.comparaciones(id_comparacion);

ALTER TABLE ONLY public.ingresos_inventario
    ADD CONSTRAINT fk_ingresos_inventario_importacion FOREIGN KEY (id_importacion) REFERENCES public.importaciones(id_importacion);

ALTER TABLE ONLY public.ingresos_inventario
    ADD CONSTRAINT fk_ingresos_inventario_proveedor FOREIGN KEY (id_proveedor) REFERENCES public.proveedores(id_proveedor);

ALTER TABLE ONLY public.planes_abastecimiento
    ADD CONSTRAINT fk_planes_abastecimiento_prediccion FOREIGN KEY (id_prediccion) REFERENCES public.predicciones_demanda(id_prediccion);

ALTER TABLE ONLY public.planes_abastecimiento
    ADD CONSTRAINT fk_planes_abastecimiento_usuario FOREIGN KEY (id_usuario) REFERENCES public.usuarios(id_usuario);

ALTER TABLE ONLY public.predicciones_demanda
    ADD CONSTRAINT fk_predicciones_demanda_modelo FOREIGN KEY (id_modelo) REFERENCES public.modelos_demanda(id_modelo);

ALTER TABLE ONLY public.predicciones_demanda
    ADD CONSTRAINT fk_predicciones_demanda_producto FOREIGN KEY (id_producto) REFERENCES public.productos(id_producto);

ALTER TABLE ONLY public.productos
    ADD CONSTRAINT fk_productos_categoria FOREIGN KEY (id_categoria) REFERENCES public.categorias(id_categoria);

ALTER TABLE ONLY public.ventas
    ADD CONSTRAINT fk_ventas_importacion FOREIGN KEY (id_importacion) REFERENCES public.importaciones(id_importacion);

ALTER TABLE ONLY public.radar_busquedas
    ADD CONSTRAINT radar_busquedas_creado_por_fkey FOREIGN KEY (creado_por) REFERENCES public.usuarios(id_usuario);

ALTER TABLE ONLY public.radar_evidencias
    ADD CONSTRAINT radar_evidencias_id_tema_fkey FOREIGN KEY (id_tema) REFERENCES public.radar_temas(id_tema);

ALTER TABLE ONLY public.radar_evidencias
    ADD CONSTRAINT radar_evidencias_registrado_por_fkey FOREIGN KEY (registrado_por) REFERENCES public.usuarios(id_usuario);

ALTER TABLE ONLY public.radar_lotes
    ADD CONSTRAINT radar_lotes_creado_por_fkey FOREIGN KEY (creado_por) REFERENCES public.usuarios(id_usuario);

ALTER TABLE ONLY public.radar_senales
    ADD CONSTRAINT radar_senales_id_lote_fkey FOREIGN KEY (id_lote) REFERENCES public.radar_lotes(id_lote);

ALTER TABLE ONLY public.radar_series
    ADD CONSTRAINT radar_series_id_tema_fkey FOREIGN KEY (id_tema) REFERENCES public.radar_temas(id_tema);

ALTER TABLE ONLY public.radar_series
    ADD CONSTRAINT radar_series_importado_por_fkey FOREIGN KEY (importado_por) REFERENCES public.usuarios(id_usuario);

ALTER TABLE ONLY public.radar_temas
    ADD CONSTRAINT radar_temas_creado_por_fkey FOREIGN KEY (creado_por) REFERENCES public.usuarios(id_usuario);

ALTER TABLE ONLY public.radar_temas
    ADD CONSTRAINT radar_temas_id_categoria_fkey FOREIGN KEY (id_categoria) REFERENCES public.categorias(id_categoria);

ALTER TABLE ONLY public.radar_temas
    ADD CONSTRAINT radar_temas_id_producto_fkey FOREIGN KEY (id_producto) REFERENCES public.productos(id_producto);

ALTER TABLE ONLY public.recuperaciones_password
    ADD CONSTRAINT recuperaciones_password_id_administrador_fkey FOREIGN KEY (id_administrador) REFERENCES public.usuarios(id_usuario);

ALTER TABLE ONLY public.recuperaciones_password
    ADD CONSTRAINT recuperaciones_password_id_usuario_fkey FOREIGN KEY (id_usuario) REFERENCES public.usuarios(id_usuario);

COMMIT;
-- Fin de la base limpia para demostracion.
