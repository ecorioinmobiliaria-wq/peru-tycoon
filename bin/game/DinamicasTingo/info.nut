/*
 * Dinámicas Tingo — Game Script para OpenTTD 15.x / 16.x
 * Cambia el crecimiento de pueblos según el servicio de transporte,
 * agrega metas anuales con premios, eventos económicos, rankings
 * y un puente con el Panel de Control (puerto de administración).
 */
class DinamicasTingo extends GSInfo {
	function GetAuthor()      { return "Ivan Rivera"; }
	function GetName()        { return "DinamicasTingo"; }
	function GetDescription() { return "Pueblos que crecen segun tu servicio, metas anuales con premio, eventos economicos, rankings y control desde el Panel."; }
	function GetVersion()     { return 1; }
	function GetDate()        { return "2026-12-06"; }
	function CreateInstance() { return "DinamicasTingo"; }
	function GetShortName()   { return "DTNG"; }
	function GetAPIVersion()  { return "15"; }
	function GetURL()         { return ""; }
	function MinVersionToLoad() { return 1; }
	function IsDeveloperOnly() { return false; }

	function GetSettings() {
		AddSetting({ name = "crecimiento_por_servicio", description = "Los pueblos crecen segun el % de pasajeros y correo transportados",
			easy_value = 1, medium_value = 1, hard_value = 1, custom_value = 1, flags = CONFIG_BOOLEAN | CONFIG_INGAME });
		AddSetting({ name = "dias_crecimiento_rapido", description = "Dias entre crecimiento con servicio excelente (menos = mas rapido)",
			min_value = 5, max_value = 120, easy_value = 15, medium_value = 25, hard_value = 40, custom_value = 25, step_size = 5, flags = CONFIG_INGAME });
		AddSetting({ name = "dias_crecimiento_lento", description = "Dias entre crecimiento con servicio minimo",
			min_value = 60, max_value = 880, easy_value = 120, medium_value = 180, hard_value = 300, custom_value = 180, step_size = 20, flags = CONFIG_INGAME });
		AddSetting({ name = "ciudades_piden_carga", description = "Pueblos grandes necesitan recibir mercancias (y comida donde exista) para crecer",
			easy_value = 0, medium_value = 1, hard_value = 1, custom_value = 1, flags = CONFIG_BOOLEAN | CONFIG_INGAME });
		AddSetting({ name = "poblacion_ciudad_grande", description = "Poblacion desde la que un pueblo pide carga",
			min_value = 500, max_value = 20000, easy_value = 3000, medium_value = 2000, hard_value = 1200, custom_value = 2000, step_size = 250, flags = CONFIG_INGAME });
		AddSetting({ name = "metas_anuales", description = "Metas anuales por empresa con premio en dinero",
			easy_value = 1, medium_value = 1, hard_value = 1, custom_value = 1, flags = CONFIG_BOOLEAN | CONFIG_INGAME });
		AddSetting({ name = "premio_porcentaje", description = "Premio por meta cumplida (% del valor de la empresa)",
			min_value = 1, max_value = 25, easy_value = 10, medium_value = 5, hard_value = 3, custom_value = 5, flags = CONFIG_INGAME });
		AddSetting({ name = "eventos", description = "Eventos economicos aleatorios (auge de pueblos, nuevas industrias, subsidios especiales)",
			easy_value = 1, medium_value = 1, hard_value = 1, custom_value = 1, flags = CONFIG_BOOLEAN | CONFIG_INGAME });
		AddSetting({ name = "rankings", description = "Tablas de clasificacion de empresas y pueblos mejor servidos",
			easy_value = 1, medium_value = 1, hard_value = 1, custom_value = 1, flags = CONFIG_BOOLEAN | CONFIG_INGAME });
		AddSetting({ name = "mapa_peru", description = "Mapa del Peru: fundar automaticamente las ciudades reales (Lima, Cusco, Iquitos...) al detectar el mapa de alturas del Peru",
			easy_value = 1, medium_value = 1, hard_value = 1, custom_value = 1, flags = CONFIG_BOOLEAN });
		AddSetting({ name = "textos_en_pueblos", description = "Mostrar estado de servicio en la ventana de cada pueblo",
			easy_value = 1, medium_value = 1, hard_value = 1, custom_value = 1, flags = CONFIG_BOOLEAN | CONFIG_INGAME });
	}
}

RegisterGS(DinamicasTingo());
