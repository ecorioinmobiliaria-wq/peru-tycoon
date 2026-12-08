/*
 * Dinámicas Tingo — lógica principal del Game Script.
 * Compatible con OpenTTD 15.x (API "15") y 16.x (usa la capa de compatibilidad del juego).
 */

require("ciudades_peru.nut");
require("region_huanuco.nut");

class DinamicasTingo extends GSController {
	/* Estado guardado en la partida */
	goals = null;          // "c<id>" -> { year, ids=[3], kinds=[3], targets=[3], done=[3] }
	goals_done = null;     // "c<id>" -> total de metas cumplidas
	league_companies = -1;
	league_towns = -1;
	league_elements = null; // lista de elementos para borrar y recrear cada mes
	story_page = -1;
	welcomed = false;
	peru_done = false;
	mapa = "";             // "peru", "region" o "" (mapa al azar)
	turistas = null;       // "c<id>" -> turistas llevados este año a pueblos turísticos

	/* Estado de trabajo (se recalcula al cargar) */
	cargo_pax = -1;
	cargo_mail = -1;
	cargo_goods = -1;
	has_water = false;
	last_month = -1;
	last_year = -1;
	town_scores = null;    // townid -> puntaje de servicio del último mes
	town_needs = null;     // townid -> true si es ciudad grande sin mercancías suficientes

	constructor() {
		this.goals = {};
		this.goals_done = {};
		this.league_elements = [];
		this.town_scores = {};
		this.town_needs = {};
		this.turistas = {};
	}
}

/* ---------- Utilidades ---------- */

function DinamicasTingo::Cfg(name) {
	return GSController.GetSetting(name);
}

function DinamicasTingo::Clamp(v, lo, hi) {
	if (v < lo) return lo;
	if (v > hi) return hi;
	return v;
}

function DinamicasTingo::DetectCargos() {
	foreach (c, _ in GSCargoList()) {
		local te = GSCargo.GetTownEffect(c);
		if (te == GSCargo.TE_PASSENGERS && this.cargo_pax == -1) this.cargo_pax = c;
		if (te == GSCargo.TE_MAIL && this.cargo_mail == -1) this.cargo_mail = c;
		if (te == GSCargo.TE_GOODS && this.cargo_goods == -1) this.cargo_goods = c;
		if (te == GSCargo.TE_WATER) this.has_water = true;
	}
	GSLog.Info("Cargas: pasajeros=" + this.cargo_pax + " correo=" + this.cargo_mail + " mercancias=" + this.cargo_goods);
}

function DinamicasTingo::Companies() {
	local list = [];
	for (local c = GSCompany.COMPANY_FIRST; c < GSCompany.COMPANY_LAST; c++) {
		if (GSCompany.ResolveCompanyID(c) != GSCompany.COMPANY_INVALID) list.append(c);
	}
	return list;
}

function DinamicasTingo::TownScore(t) {
	local pax = (this.cargo_pax >= 0) ? GSTown.GetLastMonthTransportedPercentage(t, this.cargo_pax) : 0;
	local mail = (this.cargo_mail >= 0) ? GSTown.GetLastMonthTransportedPercentage(t, this.cargo_mail) : 0;
	return { score = (pax * 7 + mail * 3) / 10, pax = pax, mail = mail };
}

/* ---------- Pueblos: crecimiento por servicio ---------- */

function DinamicasTingo::UpdateTowns() {
	local by_service = Cfg("crecimiento_por_servicio") == 1;
	local fast = Cfg("dias_crecimiento_rapido");
	local slow = Cfg("dias_crecimiento_lento");
	if (slow < fast) slow = fast;
	local need_cargo = Cfg("ciudades_piden_carga") == 1 && this.cargo_goods >= 0;
	local big_pop = Cfg("poblacion_ciudad_grande");
	local show_text = Cfg("textos_en_pueblos") == 1;
	this.town_scores = {};
	this.town_needs = {};
	foreach (t, _ in GSTownList()) {
		local s = TownScore(t);
		this.town_scores[t] <- s.score;
		local pop = GSTown.GetPopulation(t);

		/* Ritmo de crecimiento */
		local days = -1;
		if (by_service) {
			if (s.score < 5) {
				GSTown.SetGrowthRate(t, GSTown.TOWN_GROWTH_NORMAL);
			} else {
				days = slow - ((slow - fast) * (s.score - 5)) / 95;
				days = Clamp(days, 1, 880);
				GSTown.SetGrowthRate(t, days);
			}
		}

		/* Ciudades grandes piden mercancías */
		local cargo_state = 0, goal = 0, got = 0;  // 0 = no aplica, 1 = falta, 2 = abastecida
		if (this.cargo_goods >= 0) {
			if (need_cargo && pop >= big_pop) {
				goal = Clamp(pop / 25, 20, 4000);
				GSTown.SetCargoGoal(t, GSCargo.TE_GOODS, goal);
				got = GSTown.GetLastMonthReceived(t, GSCargo.TE_GOODS);
				cargo_state = (got >= goal) ? 2 : 1;
			} else if (GSTown.GetCargoGoal(t, GSCargo.TE_GOODS) > 0) {
				GSTown.SetCargoGoal(t, GSCargo.TE_GOODS, 0);
			}
		}
		this.town_needs[t] <- (cargo_state == 1);
		/* Clima tropical: no se exige agua para crecer (en el mapa del Perú no hay torres de agua en el desierto) */
		if (this.has_water && GSTown.GetCargoGoal(t, GSCargo.TE_WATER) != 0) GSTown.SetCargoGoal(t, GSCargo.TE_WATER, 0);

		if (show_text) {
			local g = this.cargo_goods;
			local txt;
			if (days > 0) {
				if (cargo_state == 0) txt = GSText(GSText.STR_TOWN_TEXT_FAST, s.score, s.pax, s.mail, days);
				else txt = GSText(cargo_state == 1 ? GSText.STR_TOWN_TEXT_FAST_NEED : GSText.STR_TOWN_TEXT_FAST_OK, s.score, s.pax, s.mail, days, g, goal, g, got);
			} else {
				if (cargo_state == 0) txt = GSText(GSText.STR_TOWN_TEXT_NORMAL, s.score, s.pax, s.mail);
				else txt = GSText(cargo_state == 1 ? GSText.STR_TOWN_TEXT_NORMAL_NEED : GSText.STR_TOWN_TEXT_NORMAL_OK, s.score, s.pax, s.mail, g, goal, g, got);
			}
			GSTown.SetText(t, txt);
		}
	}
}

/* ---------- Metas anuales ---------- */

function DinamicasTingo::DeliveredThisYear(c) {
	local month = GSDate.GetMonth(GSDate.GetCurrentDate());
	local total = 0;
	for (local q = 0; q <= (month - 1) / 3; q++) {
		local v = GSCompany.GetQuarterlyCargoDelivered(c, q);
		if (v > 0) total += v;
	}
	return total;
}

function DinamicasTingo::DeliveredLastYear(c) {
	local month = GSDate.GetMonth(GSDate.GetCurrentDate());
	local first = (month - 1) / 3 + 1;
	local total = 0;
	for (local q = first; q < first + 4 && q <= GSCompany.EARLIEST_QUARTER; q++) {
		local v = GSCompany.GetQuarterlyCargoDelivered(c, q);
		if (v > 0) total += v;
	}
	return total;
}

function DinamicasTingo::TownsServed(c) {
	local n = 0;
	foreach (t, _ in GSTownList()) {
		if (GSTown.GetRating(t, c) != GSTown.TOWN_RATING_NONE) n++;
	}
	return n;
}

function DinamicasTingo::CompanyValue(c) {
	local v = GSCompany.GetQuarterlyCompanyValue(c, GSCompany.CURRENT_QUARTER);
	if (v <= 0) v = GSCompany.GetQuarterlyCompanyValue(c, 1);
	return (v > 0) ? v : 0;
}

function DinamicasTingo::RemoveGoals(key) {
	if (!(key in this.goals)) return;
	foreach (id in this.goals[key].ids) {
		if (GSGoal.IsValidGoal(id)) GSGoal.Remove(id);
	}
	delete this.goals[key];
}

function DinamicasTingo::CreateGoals(c, year) {
	local key = "c" + c;
	RemoveGoals(key);
	if (Cfg("metas_anuales") != 1) return;

	local value = CompanyValue(c);
	local t_value = value * 14 / 10;
	if (t_value < value + 100000) t_value = value + 100000;
	if (t_value < 250000) t_value = 250000;

	local t_cargo = DeliveredLastYear(c) * 12 / 10;
	if (t_cargo < 2000) t_cargo = 2000;

	local town_count = GSTownList().Count();
	local t_towns = Clamp(TownsServed(c) + 2, 3, (town_count > 3) ? town_count : 3);

	local ids = [
		GSGoal.New(c, GSText(GSText.STR_GOAL_VALUE, t_value, year), GSGoal.GT_COMPANY, c),
		GSGoal.New(c, GSText(GSText.STR_GOAL_CARGO, t_cargo, year), GSGoal.GT_COMPANY, c),
		GSGoal.New(c, GSText(GSText.STR_GOAL_TOWNS, t_towns, year), GSGoal.GT_COMPANY, c)
	];
	this.goals[key] <- { year = year, ids = ids, kinds = ["valor", "carga", "pueblos"], targets = [t_value, t_cargo, t_towns], done = [false, false, false] };
	GSLog.Info("Metas " + year + " para empresa " + c + ": valor " + t_value + ", carga " + t_cargo + ", pueblos " + t_towns);
}

function DinamicasTingo::UpdateGoals() {
	foreach (c in Companies()) {
		local key = "c" + c;
		if (!(key in this.goals)) continue;
		local g = this.goals[key];
		local current = [CompanyValue(c), DeliveredThisYear(c), TownsServed(c)];
		for (local i = 0; i < 3; i++) {
			if (!GSGoal.IsValidGoal(g.ids[i])) continue;
			if (g.done[i]) continue;
			if (i == 0) GSGoal.SetProgress(g.ids[i], GSText(GSText.STR_PROGRESS_MONEY, current[i]));
			else GSGoal.SetProgress(g.ids[i], GSText(GSText.STR_PROGRESS_NUM, current[i], g.targets[i]));
			if (current[i] >= g.targets[i]) {
				g.done[i] = true;
				GSGoal.SetCompleted(g.ids[i], true);
				GSGoal.SetProgress(g.ids[i], GSText(GSText.STR_PROGRESS_DONE));
				local reward = CompanyValue(c) * Cfg("premio_porcentaje") / 100;
				if (reward < 50000) reward = 50000;
				GSCompany.ChangeBankBalance(c, reward, GSCompany.EXPENSES_OTHER, GSMap.TILE_INVALID);
				GSNews.Create(GSNews.NT_GENERAL, GSText(GSText.STR_NEWS_GOAL_DONE, c, reward), c, GSNews.NR_NONE, 0);
				if (!(key in this.goals_done)) this.goals_done[key] <- 0;
				this.goals_done[key]++;
				SafeSend({ tipo = "meta_cumplida", empresa = c, meta = g.kinds[i], premio = reward });
			}
		}
	}
}

function DinamicasTingo::NewYear(year) {
	TourismYear();
	foreach (c in Companies()) {
		local key = "c" + c;
		if (key in this.goals) {
			local g = this.goals[key];
			for (local i = 0; i < 3; i++) {
				if (!g.done[i] && GSGoal.IsValidGoal(g.ids[i])) GSGoal.SetProgress(g.ids[i], GSText(GSText.STR_PROGRESS_FAILED));
			}
		}
		CreateGoals(c, year);
	}
}

/* ---------- Eventos ---------- */

function DinamicasTingo::EventBoom(forced = false) {
	local best = -1, best_score = 39;
	foreach (t, s in this.town_scores) {
		if (s > best_score || (s == best_score && best != -1 && GSBase.Chance(1, 2))) { best = t; best_score = s; }
	}
	if (best == -1 && forced) {
		/* Pedido desde el Panel: si nadie tiene buen servicio, premia al pueblo más grande */
		local towns = GSTownList();
		towns.Valuate(GSTown.GetPopulation);
		if (!towns.IsEmpty()) best = towns.Begin();
	}
	if (best == -1) return false;
	local houses = Clamp(3 + GSTown.GetPopulation(best) / 400, 3, 25);
	if (!GSTown.ExpandTown(best, houses)) return false;
	GSNews.Create(GSNews.NT_ECONOMY, GSText(GSText.STR_NEWS_BOOM, best), GSCompany.COMPANY_INVALID, GSNews.NR_TOWN, best);
	SafeSend({ tipo = "evento", evento = "auge", pueblo = best, nombre = GSTown.GetName(best), casas = houses });
	return true;
}

function DinamicasTingo::EventIndustry() {
	local types = GSIndustryTypeList();
	types.Valuate(GSIndustryType.CanProspectIndustry);
	types.KeepValue(1);
	if (types.IsEmpty()) return false;
	types.Valuate(GSBase.RandItem);
	types.Sort(GSList.SORT_BY_VALUE, GSList.SORT_DESCENDING);
	local before = GSIndustryList();
	foreach (it, _ in types) {
		if (!GSIndustryType.ProspectIndustry(it)) continue;
		/* Buscar la industria recién creada */
		local after = GSIndustryList();
		after.RemoveList(before);
		local ind = after.IsEmpty() ? -1 : after.Begin();
		if (ind != -1) {
			GSNews.Create(GSNews.NT_ECONOMY, GSText(GSText.STR_NEWS_INDUSTRY, ind), GSCompany.COMPANY_INVALID, GSNews.NR_INDUSTRY, ind);
		}
		SafeSend({ tipo = "evento", evento = "industria", industria = GSIndustryType.GetName(it), id = ind });
		return true;
	}
	return false;
}

function DinamicasTingo::EventSubsidy() {
	if (this.cargo_pax < 0) return false;
	local towns = GSTownList();
	towns.Valuate(GSTown.GetPopulation);
	towns.KeepAboveValue(299);
	if (towns.Count() < 2) return false;
	towns.Valuate(GSBase.RandItem);
	local list = [];
	foreach (t, _ in towns) list.append(t);
	for (local i = 0; i < list.len() && i < 15; i++) {
		for (local j = i + 1; j < list.len() && j < 30; j++) {
			local d = GSTown.GetDistanceManhattanToTile(list[i], GSTown.GetLocation(list[j]));
			if (d >= 30 && d <= 150) {
				if (GSSubsidy.Create(this.cargo_pax, GSSubsidy.SPT_TOWN, list[i], GSSubsidy.SPT_TOWN, list[j])) {
					SafeSend({ tipo = "evento", evento = "subsidio", desde = GSTown.GetName(list[i]), hasta = GSTown.GetName(list[j]) });
					return true;
				}
			}
		}
	}
	return false;
}

function DinamicasTingo::MonthlyEvents() {
	if (Cfg("eventos") != 1) return;
	local r = GSBase.RandRange(100);
	if (r < 12) EventBoom();
	else if (r < 20) EventIndustry();
	else if (r < 30) EventSubsidy();
}

/* ---------- Rankings y libro de historia ---------- */

function DinamicasTingo::SetupStory() {
	if (this.story_page != -1 && GSStoryPage.IsValidStoryPage(this.story_page)) return;
	this.story_page = GSStoryPage.New(GSCompany.COMPANY_INVALID, GSText(GSText.STR_STORY_TITLE));
	foreach (s in [GSText.STR_STORY_1, GSText.STR_STORY_2, GSText.STR_STORY_3, GSText.STR_STORY_4]) {
		GSStoryPage.NewElement(this.story_page, GSStoryPage.SPET_TEXT, 0, GSText(s));
	}
}

function DinamicasTingo::UpdateLeagues() {
	if (Cfg("rankings") != 1) return;
	if (this.league_companies == -1 || !GSLeagueTable.IsValidLeagueTable(this.league_companies)) {
		this.league_companies = GSLeagueTable.New(GSText(GSText.STR_LEAGUE_COMPANIES_TITLE), GSText(GSText.STR_LEAGUE_COMPANIES_HEADER), GSText(GSText.STR_LEAGUE_FOOTER));
	}
	if (this.league_towns == -1 || !GSLeagueTable.IsValidLeagueTable(this.league_towns)) {
		this.league_towns = GSLeagueTable.New(GSText(GSText.STR_LEAGUE_TOWNS_TITLE), GSText(GSText.STR_LEAGUE_TOWNS_HEADER), GSText(GSText.STR_LEAGUE_FOOTER));
	}
	foreach (e in this.league_elements) {
		if (GSLeagueTable.IsValidLeagueTableElement(e)) GSLeagueTable.RemoveElement(e);
	}
	this.league_elements = [];

	foreach (c in Companies()) {
		local key = "c" + c;
		local perf = GSCompany.GetQuarterlyPerformanceRating(c, 1);
		if (perf < 0) perf = 0;
		local bonus = (key in this.goals_done) ? this.goals_done[key] * 150 : 0;
		local score = perf + bonus;
		local e = GSLeagueTable.NewElement(this.league_companies, score, c,
			GSText(GSText.STR_LEAGUE_COMPANY_ROW, c), GSText(GSText.STR_LEAGUE_COMPANY_SCORE, score, CompanyValue(c)),
			GSLeagueTable.LINK_COMPANY, c);
		this.league_elements.append(e);
	}

	local towns = GSTownList();
	towns.Valuate(GSTown.GetPopulation);
	towns.KeepAboveValue(0);
	local ranked = GSList();
	foreach (t, _ in towns) {
		if (t in this.town_scores && this.town_scores[t] > 0) ranked.AddItem(t, this.town_scores[t]);
	}
	ranked.Sort(GSList.SORT_BY_VALUE, GSList.SORT_DESCENDING);
	ranked.KeepTop(10);
	foreach (t, s in ranked) {
		local e = GSLeagueTable.NewElement(this.league_towns, s, GSCompany.COMPANY_INVALID,
			GSText(GSText.STR_LEAGUE_TOWN_ROW, t, GSTown.GetPopulation(t)), GSText(GSText.STR_LEAGUE_TOWN_SCORE, s),
			GSLeagueTable.LINK_TOWN, t);
		this.league_elements.append(e);
	}
}

/* ---------- Puente con el Panel de Control (puerto admin) ---------- */

/* OpenTTD 15/16 se cierra si un mensaje al puerto admin supera ~1460 bytes,
 * así que todo se envía en mensajes pequeños y se mide antes de enviar. */
function DinamicasTingo::JsonSize(v) {
	switch (typeof(v)) {
		case "string": return v.len() + 2 + v.len() / 4;
		case "integer": return 20;
		case "bool": return 5;
		case "null": return 4;
		case "array": { local n = 2; foreach (x in v) n += JsonSize(x) + 1; return n; }
		case "table": { local n = 2; foreach (k, x in v) n += JsonSize("" + k) + 1 + JsonSize(x) + 1; return n; }
	}
	return 16;
}

function DinamicasTingo::SafeSend(t) {
	if (JsonSize(t) > 1200) {
		GSLog.Warning("Mensaje al panel demasiado grande, no se envía (" + ("tipo" in t ? t.tipo : "?") + ")");
		return false;
	}
	return GSAdmin.Send(t);
}

function DinamicasTingo::Short(name, max) {
	if (name == null) return "";
	return (name.len() > max) ? name.slice(0, max) : name;
}

function DinamicasTingo::SendStatus(kind) {
	local d = GSDate.GetCurrentDate();
	local companies = Companies();
	local list = GSTownList();
	list.Valuate(GSTown.GetPopulation);
	list.Sort(GSList.SORT_BY_VALUE, GSList.SORT_DESCENDING);
	list.KeepTop(25);

	SafeSend({ tipo = kind, anio = GSDate.GetYear(d), mes = GSDate.GetMonth(d), dia = GSDate.GetDayOfMonth(d),
		total_pueblos = GSTownList().Count(), n_empresas = companies.len(), n_pueblos = list.Count() });

	foreach (c in companies) {
		local key = "c" + c;
		local g = (key in this.goals) ? this.goals[key] : null;
		local metas = [];
		if (g != null) {
			for (local i = 0; i < 3; i++) metas.append({ tipo = g.kinds[i], objetivo = g.targets[i], cumplida = g.done[i] });
		}
		SafeSend({ tipo = "estado_empresa", id = c, nombre = Short(GSCompany.GetName(c), 60), dinero = GSCompany.GetBankBalance(c),
			valor = CompanyValue(c), carga_anio = DeliveredThisYear(c), pueblos = TownsServed(c),
			metas_cumplidas = (key in this.goals_done) ? this.goals_done[key] : 0, metas = metas });
	}
	foreach (t, pop in list) {
		local s = TownScore(t);
		SafeSend({ tipo = "estado_pueblo", id = t, nombre = Short(GSTown.GetName(t), 60), poblacion = pop, servicio = s.score,
			pasajeros = s.pax, correo = s.mail, dias_crecimiento = GSTown.GetGrowthRate(t), ciudad = GSTown.IsCity(t),
			necesita_carga = (t in this.town_needs) ? this.town_needs[t] : false });
	}
}

function DinamicasTingo::HandleAdmin(data) {
	if (typeof(data) != "table" || !("accion" in data)) {
		SafeSend({ tipo = "error", mensaje = "Falta 'accion'" });
		return;
	}
	local a = data.accion;
	local ok = false;
	if (a == "estado") {
		SendStatus("estado");
		return;
	} else if (a == "expandir" && ("pueblo" in data)) {
		local casas = ("casas" in data) ? Clamp(data.casas, 1, 200) : 10;
		ok = GSTown.IsValidTown(data.pueblo) && GSTown.ExpandTown(data.pueblo, casas);
	} else if (a == "bono" && ("empresa" in data) && ("monto" in data)) {
		local c = GSCompany.ResolveCompanyID(data.empresa);
		if (c != GSCompany.COMPANY_INVALID) {
			ok = GSCompany.ChangeBankBalance(c, data.monto, GSCompany.EXPENSES_OTHER, GSMap.TILE_INVALID);
			if (ok) GSNews.Create(GSNews.NT_GENERAL, GSText(GSText.STR_NEWS_BONUS, c, data.monto), c, GSNews.NR_NONE, 0);
		}
	} else if (a == "anuncio" && ("texto" in data)) {
		ok = GSNews.Create(GSNews.NT_GENERAL, GSText(GSText.STR_NEWS_ADMIN, "" + data.texto), GSCompany.COMPANY_INVALID, GSNews.NR_NONE, 0);
	} else if (a == "evento" && ("tipo" in data)) {
		if (data.tipo == "auge") ok = EventBoom(true);
		else if (data.tipo == "industria") ok = EventIndustry();
		else if (data.tipo == "subsidio") ok = EventSubsidy();
	} else if (a == "metas_nuevas") {
		local y = GSDate.GetYear(GSDate.GetCurrentDate());
		foreach (c in Companies()) CreateGoals(c, y);
		ok = true;
	} else if (a == "actualizar") {
		UpdateTowns(); UpdateGoals(); UpdateLeagues();
		ok = true;
	} else {
		SafeSend({ tipo = "error", mensaje = "Accion desconocida o faltan datos: " + a });
		return;
	}
	SafeSend({ tipo = "respuesta", accion = a, ok = ok, error = ok ? "" : GSError.GetLastErrorString() });
}

function DinamicasTingo::HandleEvents() {
	while (GSEventController.IsEventWaiting()) {
		local e = GSEventController.GetNextEvent();
		if (e == null) continue;
		local type = e.GetEventType();
		if (type == GSEvent.ET_ADMIN_PORT) {
			HandleAdmin(GSEventAdminPort.Convert(e).GetObject());
		} else if (type == GSEvent.ET_COMPANY_NEW) {
			local c = GSEventCompanyNew.Convert(e).GetCompanyID();
			CreateGoals(c, GSDate.GetYear(GSDate.GetCurrentDate()));
		} else if (type == GSEvent.ET_COMPANY_BANKRUPT) {
			RemoveGoals("c" + GSEventCompanyBankrupt.Convert(e).GetCompanyID());
		}
	}
}

/* ---------- Mapa del Perú: ciudades reales ---------- */

function DinamicasTingo::MapMatches(control) {
	if (GSMap.GetMapSizeX() != 2048 || GSMap.GetMapSizeY() != 2048) return false;
	foreach (p in control) {
		local tile = GSMap.GetTileIndex(p.x, p.y);
		if (GSTile.IsWaterTile(tile) != p.agua) return false;
	}
	return true;
}

/** Qué mapa de Peru Tycoon es este: "peru", "region" o "". */
function DinamicasTingo::DetectMap() {
	if (MapMatches(PERU_CONTROL)) return "peru";
	if (MapMatches(REGION_HUANUCO.control)) return "region";
	return "";
}

function DinamicasTingo::FoundPeruCity(c) {
	/* Si ya existe un pueblo con ese nombre (generado al azar), se le cambia el nombre */
	foreach (t, _ in GSTownList()) {
		if (GSTown.GetName(t) == c.n) GSTown.SetName(t, c.n + " Viejo");
	}
	local layout = c.ciudad ? GSTown.ROAD_LAYOUT_BETTER_ROADS : GSTown.ROAD_LAYOUT_ORIGINAL;
	for (local r = 0; r <= 20; r++) {
		for (local dx = -r; dx <= r; dx++) {
			for (local dy = -r; dy <= r; dy++) {
				if (dx != r && dx != -r && dy != r && dy != -r) continue;   // solo el anillo de radio r
				local tile = GSMap.GetTileIndex(c.x + dx, c.y + dy);
				if (!GSMap.IsValidTile(tile) || GSTile.IsWaterTile(tile)) continue;
				if (GSTown.FoundTown(tile, c.tam, c.ciudad, layout, c.n)) {
					local t = TownByName(c.n);
					if (t != null) {
						/* Población inicial al doble: se agregan casas hasta duplicarla (o hasta 4 intentos) */
						local meta = GSTown.GetPopulation(t) * 2;
						for (local k = 0; k < 4 && GSTown.GetPopulation(t) < meta; k++) {
							GSTown.ExpandTown(t, GSTown.GetHouseCount(t));
						}
						GSLog.Info(c.n + ": " + GSTown.GetPopulation(t) + " habitantes (meta " + meta + ")");
					}
					return true;
				}
			}
		}
	}
	GSLog.Warning("No se pudo fundar " + c.n);
	return false;
}

function DinamicasTingo::FoundCities(lista, inicio) {
	local ok = 0;
	foreach (c in lista) {
		if (FoundPeruCity(c)) ok++;
	}
	GSLog.Info("Mapa: " + ok + " de " + lista.len() + " ciudades fundadas");
	SafeSend({ tipo = "mapa_peru", mapa = this.mapa, ciudades = ok });
	foreach (c in lista) {
		if (c.n == inicio) {
			GSViewport.ScrollEveryoneTo(GSMap.GetTileIndex(c.x, c.y));
			break;
		}
	}
}

/** Tipo de industria por su papel, buscando por etiqueta de carga (los nombres cambian con el idioma). */
function DinamicasTingo::CargoLabels(list) {
	local out = [];
	foreach (c, _ in list) out.append(GSCargo.GetCargoLabel(c));
	return out;
}

/** Tipo de industria por su papel, buscando por etiqueta de carga (los nombres cambian con el idioma). */
function DinamicasTingo::IndustryTypeFor(papel) {
	foreach (t, _ in GSIndustryTypeList()) {
		local prod = CargoLabels(GSIndustryType.GetProducedCargo(t));
		local acc = CargoLabels(GSIndustryType.GetAcceptedCargo(t));
		local raw = GSIndustryType.IsRawIndustry(t);
		local p = function(l, lista) {
			foreach (x in lista) if (x == l) return true;
			return false;
		};
		switch (papel) {
			case "pozo":       if (raw && p("OIL_", prod)) return t; break;
			case "refineria":  if (p("OIL_", acc)) return t; break;
			case "platano":    if (raw && p("FRUT", prod)) return t; break;
			case "caucho":     if (raw && p("RUBR", prod)) return t; break;
			case "maiz":       if (raw && p("MAIZ", prod)) return t; break;
			case "cobre":      if (raw && p("CORE", prod)) return t; break;
			case "aserradero": if (p("WOOD", prod)) return t; break;
			case "alimentos":  if (p("FOOD", prod)) return t; break;
			case "fabrica":    if (p("GOOD", prod) && p("RUBR", acc)) return t; break;
		}
	}
	return null;
}

function DinamicasTingo::BuildIndustries(lista) {
	local ok = 0;
	local tipos = {};
	foreach (i in lista) {
		if (!(i.tipo in tipos)) tipos[i.tipo] <- IndustryTypeFor(i.tipo);
		local t = tipos[i.tipo];
		if (t == null) { GSLog.Warning("Sin tipo de industria para " + i.tipo); continue; }
		local hecho = false;
		for (local r = 0; r <= 24 && !hecho; r += 2) {
			for (local dx = -r; dx <= r && !hecho; dx += 2) {
				for (local dy = -r; dy <= r && !hecho; dy += 2) {
					if (dx != r && dx != -r && dy != r && dy != -r) continue;
					local tile = GSMap.GetTileIndex(i.x + dx, i.y + dy);
					if (!GSMap.IsValidTile(tile)) continue;
					hecho = GSIndustryType.BuildIndustry(t, tile);
				}
			}
		}
		if (hecho) ok++; else GSLog.Warning("No se pudo construir " + i.tipo + " en " + i.x + "," + i.y);
	}
	GSLog.Info("Industrias de la región: " + ok + " de " + lista.len());
}

function DinamicasTingo::PlaceAttractions(lista) {
	foreach (a in lista) GSSign.BuildSign(GSMap.GetTileIndex(a.x, a.y), "* " + a.n);
}

/** Pueblo por nombre (o null). */
function DinamicasTingo::TownByName(nombre) {
	foreach (t, _ in GSTownList()) {
		if (GSTown.GetName(t) == nombre) return t;
	}
	return null;
}

/** Turismo: cada pasajero llevado a un pueblo turístico paga un bono a la empresa. */
function DinamicasTingo::Tourism() {
	if (this.mapa != "region" || this.cargo_pax == -1) return;
	foreach (c in Companies()) {
		local key = "c" + c;
		if (!(key in this.turistas)) this.turistas[key] <- 0;
		local bono_total = 0;
		local hq = GSCompany.GetCompanyHQ(c);
		foreach (tz in REGION_HUANUCO.turismo) {
			local t = TownByName(tz.n);
			if (t == null) continue;
			local n = GSCargoMonitor.GetTownDeliveryAmount(c, this.cargo_pax, t, true);
			if (n <= 0) continue;
			this.turistas[key] += n;
			bono_total += n * tz.bono;
		}
		if (bono_total > 0) GSCompany.ChangeBankBalance(c, bono_total, GSCompany.EXPENSES_OTHER, GSMap.IsValidTile(hq) ? hq : GSMap.GetTileIndex(1, 1));
	}
}

function DinamicasTingo::TourismYear() {
	if (this.mapa != "region") return;
	foreach (c in Companies()) {
		local key = "c" + c;
		local n = (key in this.turistas) ? this.turistas[key] : 0;
		if (n > 0) GSNews.Create(GSNews.NT_GENERAL, GSText(GSText.STR_NEWS_TURISMO, n), c, GSNews.NR_NONE, 0);
		this.turistas[key] <- 0;
	}
}

function DinamicasTingo::SetupMap() {
	this.mapa = DetectMap();
	if (this.mapa == "peru") {
		FoundCities(PERU_CIUDADES, "Lima");
	} else if (this.mapa == "region") {
		FoundCities(REGION_HUANUCO.ciudades, REGION_HUANUCO.inicio);
		BuildIndustries(REGION_HUANUCO.industrias);
		PlaceAttractions(REGION_HUANUCO.atractivos);
		GSNews.Create(GSNews.NT_GENERAL, GSText(GSText.STR_NEWS_REGION), GSCompany.COMPANY_INVALID, GSNews.NR_NONE, 0);
	}
}

/* ---------- Ciclo principal ---------- */

function DinamicasTingo::Monthly() {
	UpdateTowns();
	UpdateGoals();
	MonthlyEvents();
	Tourism();
	UpdateLeagues();
	SendStatus("reporte_mensual");
}

function DinamicasTingo::Start() {
	DetectCargos();
	if (!this.peru_done && Cfg("mapa_peru") == 1) SetupMap();
	this.peru_done = true;
	SetupStory();
	local d = GSDate.GetCurrentDate();
	this.last_month = GSDate.GetMonth(d);
	this.last_year = GSDate.GetYear(d);

	if (!this.welcomed) {
		GSNews.Create(GSNews.NT_GENERAL, GSText(GSText.STR_NEWS_WELCOME), GSCompany.COMPANY_INVALID, GSNews.NR_NONE, 0);
		this.welcomed = true;
	}
	foreach (c in Companies()) {
		if (!(("c" + c) in this.goals)) CreateGoals(c, this.last_year);
	}
	UpdateTowns();
	UpdateLeagues();
	SafeSend({ tipo = "inicio", script = "Dinamicas Tingo", version = 1 });

	while (true) {
		HandleEvents();
		d = GSDate.GetCurrentDate();
		local m = GSDate.GetMonth(d), y = GSDate.GetYear(d);
		if (y != this.last_year) {
			this.last_year = y;
			NewYear(y);
		}
		if (m != this.last_month) {
			this.last_month = m;
			Monthly();
		}
		GSController.Sleep(37);
	}
}

/* ---------- Guardar / cargar ---------- */

function DinamicasTingo::Save() {
	return {
		goals = this.goals, goals_done = this.goals_done,
		league_companies = this.league_companies, league_towns = this.league_towns,
		league_elements = this.league_elements, story_page = this.story_page, welcomed = this.welcomed,
		peru_done = this.peru_done, mapa = this.mapa, turistas = this.turistas
	};
}

function DinamicasTingo::Load(version, data) {
	if ("goals" in data) this.goals = data.goals;
	if ("goals_done" in data) this.goals_done = data.goals_done;
	if ("league_companies" in data) this.league_companies = data.league_companies;
	if ("league_towns" in data) this.league_towns = data.league_towns;
	if ("league_elements" in data) this.league_elements = data.league_elements;
	if ("story_page" in data) this.story_page = data.story_page;
	if ("welcomed" in data) this.welcomed = data.welcomed;
	if ("peru_done" in data) this.peru_done = data.peru_done;
	if ("mapa" in data) this.mapa = data.mapa;
	if ("turistas" in data) this.turistas = data.turistas;
}
