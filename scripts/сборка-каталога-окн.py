# -*- coding: utf-8 -*-
"""Сборка страницы «Электронный каталог ОКН Курской области» (v2).
Берёт ПОЛНЫЙ стилевой блок исходной страницы (урбанхаб/окн-курск.html),
добавляет каталог-стили и тело каталога — дизайн сайта не нарушается."""
import io, json, re, sys

SRC = 'урбанхаб/окн-курск.html'
OUT = 'урбанхаб/каталог-окн.html'

src = io.open(SRC, encoding='utf-8').read()

# --- 1a. Реестр ЕГРОКН (полный перечень объектов области) ---
with io.open('documents/каталог-окн/егрокн-реестр-курск.json', encoding='utf-8') as _f:
    REGISTRY_JS = json.dumps(json.load(_f)['objects'], ensure_ascii=False)

# --- 1. Полный <style> исходника ---
m = re.search(r'<style>\n(.*?)\n</style>', src, re.S)
if not m:
    sys.exit('base style not found')
base_css = m.group(1)

# --- 2. Навигация (пункт «Каталог ОКН» уже добавлен в исходник) ---
m = re.search(r'(<nav class="site-nav".*?</nav>)', src, re.S)
if not m:
    sys.exit('nav not found')
nav = m.group(1)
if '/урбанхаб/каталог-окн' not in nav:
    anchor = '<li><a href="/урбанхаб/окн-курск">Карта ОКН Курской области</a></li>'
    if anchor not in nav:
        sys.exit('anchor li not found')
    nav = nav.replace(anchor, anchor + '\n                    <li><a href="/урбанхаб/каталог-окн">Каталог ОКН Курской области</a></li>')

# --- 3. Подвал ---
m = re.search(r'(<footer class="site-footer">.*?</footer>)', src, re.S)
if not m:
    sys.exit('footer not found')
footer = m.group(1)

# --- 4. Скрипты ---
m = re.search(r'(    <script>\n        // Анимация появления элементов.*?</script>)', src, re.S)
if not m:
    sys.exit('fade script not found')
script_fade = m.group(1)
m = re.search(r'(<script>\n\(function \(\) \{\n    const nav = document\.querySelector\(\'\.site-nav\'\).*?</script>)', src, re.S)
if not m:
    sys.exit('nav script not found')
script_nav = m.group(1)

# --- 5. Тело каталога ---
BODY = r"""
    <div class="container">
        <!-- Header -->
        <header class="header fade-in">
            <h1>Электронный каталог ОКН Курской области</h1>
            <p class="header-sub">Храмы, усадьбы, гражданская архитектура и памятные места — по перечням Управления по государственной охране объектов культурного наследия и открытым данным ЕГРОКН</p>
            <div class="stats">
                <span class="stat-chip" id="stat-total"></span>
                <span class="stat-chip stat-chip--federal" id="stat-federal"></span>
                <span class="stat-chip stat-chip--regional" id="stat-regional"></span>
                <span class="stat-chip stat-chip--local" id="stat-local"></span>
                <span class="stat-chip stat-chip--registry" id="stat-registry"></span>
            </div>
            <div class="header-actions">
                <a class="law-link" href="https://xn------5cdadg1dffdbarxofc0ahvifsn.xn--p1ai/okn-map-v2.html" target="_blank" rel="noopener noreferrer">Интерактивная карта ОКН (3018 объектов) →</a>
            </div>
        </header>

        <!-- Development note -->
        <section class="dev-note fade-in">
            <strong>Каталог пополняется.</strong> Сейчас в нём 27 знаковых объектов с подробными описаниями и полный реестр объектов культурного наследия Курской области из официального дампа ЕГРОКН (портал открытых данных Минкультуры России, версия 70 от 30.10.2026). Названия, адреса, регистрационные номера и категории значения сверены с реестром. Статусы «Выявленные», «Утраченные» и «Без статуса» (как в легенде карты РСК) в ЕГРОКН не встречаются: выявленные объекты ещё не включены в реестр, утраченные из него исключаются — их перечни может предоставить Управление по государственной охране ОКН. Полный перечень — также на <a href="/урбанхаб/окн-курск">интерактивной карте ОКН</a>.
        </section>

        <!-- Toolbar -->
        <section class="toolbar fade-in">
            <div class="search-box">
                <input type="text" id="search" placeholder="Поиск: название, адрес, год…" autocomplete="off">
            </div>
            <div class="toolbar-row">
                <div class="status-chips" id="status-chips">
                    <button class="chip active" data-status="all">Все</button>
                    <button class="chip" data-status="federal">Федеральные</button>
                    <button class="chip" data-status="regional">Региональные</button>
                    <button class="chip" data-status="local">Местные</button>
                    <button class="chip" data-status="identified">Выявленные</button>
                    <button class="chip" data-status="lost">Утраченные</button>
                    <button class="chip" data-status="nostatus">Без статуса</button>
                    <button class="chip" data-status="registry">ЕГРОКН</button>
                </div>
                <div class="toolbar-selects">
                    <select id="type-filter" aria-label="Тип объекта">
                        <option value="all">Все типы</option>
                        <option value="temple">Храмы и монастыри</option>
                        <option value="estate">Усадьбы и парки</option>
                        <option value="civil">Гражданская архитектура</option>
                        <option value="culture">Культура и память</option>
                    </select>
                    <select id="sort" aria-label="Сортировка">
                        <option value="name">По названию</option>
                        <option value="year">От древних</option>
                        <option value="year-desc">От новых</option>
                    </select>
                </div>
            </div>
        </section>

        <p class="results-info" id="results-info"></p>

        <!-- Cards -->
        <section class="cards" id="cards"></section>
        <div class="load-more-wrap"><button class="chip" id="load-more" style="display:none">Показать ещё</button></div>

        <!-- Sources -->
        <section class="sources fade-in">
            <div class="section-title">
                <h2>Источники данных</h2>
            </div>
            <div class="sources-grid">
                <div class="source-card">
                    <h3>Перечни Управления по государственной охране ОКН Курской области</h3>
                    <p>Объекты по перечням Управления по государственной охране объектов культурного наследия Курской области</p>
                    <a href="https://kursk.ru/residents/kultura-i-turizm/kulturnoe-nasledie/" target="_blank" rel="noopener noreferrer">Перечни объектов культурного наследия</a>
                </div>
                <div class="source-card">
                    <h3>Карта ОКН Курской области</h3>
                    <p>Интерактивная карта сообщества «Реновация Соловьиного края» — 3018 объектов со слоями по категориям</p>
                    <a href="https://xn------5cdadg1dffdbarxofc0ahvifsn.xn--p1ai/okn-map-v2.html" target="_blank" rel="noopener noreferrer">Открыть карту</a>
                </div>
                <div class="source-card">
                    <h3>АИС «ЕГРОКН» (Минкультуры России)</h3>
                    <p>Официальный портал реестра; публичные сведения также предоставляются порталом открытых данных Минкультуры России (REST API — по персональному ключу)</p>
                    <a href="https://okn.mkrf.ru/" target="_blank" rel="noopener noreferrer">Портал АИС «ЕГРОКН»</a>
                    <a href="https://opendata.mkrf.ru/" target="_blank" rel="noopener noreferrer">Открытые данные (API)</a>
                </div>
            </div>
            <div class="disclaimer">
                <strong>Правовая информация.</strong> Объекты обозначены без защитных и охранных зон, что следует учитывать согласно <a href="https://www.consultant.ru/document/cons_doc_LAW_37318/12bab00129e1f67054f2ff8c4a9222f95908593d/" target="_blank" rel="noopener noreferrer">статье 34 федерального закона № 73-ФЗ</a>. Каталог носит информационный характер и не заменяет официальные перечни и АИС «ЕГРОКН» (okn.mkrf.ru).
            </div>
        </section>
    </div>

    <!-- Modal -->
    <div class="modal-backdrop" id="modal-backdrop">
        <div class="modal" role="dialog" aria-modal="true">
            <div class="modal-hero" id="modal-hero">
                <span class="badge" id="modal-badge"></span>
                <button class="modal-close" id="modal-close" aria-label="Закрыть">✕</button>
            </div>
            <div class="modal-body">
                <h2 id="modal-title"></h2>
                <p class="modal-sub" id="modal-sub"></p>
                <div class="props">
                    <div class="prop"><b>Статус</b><span id="prop-status"></span></div>
                    <div class="prop"><b>Адрес</b><span id="prop-address"></span></div>
                    <div class="prop"><b>Даты</b><span id="prop-years"></span></div>
                    <div class="prop"><b>ЕГРОКН</b><span id="prop-egrkn"></span></div>
                </div>
                <p class="desc" id="modal-desc"></p>
                <p class="fact" id="modal-fact"></p>
                <div class="modal-links">
                    <a id="modal-yandex" target="_blank" rel="noopener noreferrer">Открыть в Яндекс Картах</a>
                    <a id="modal-rsk" href="https://xn------5cdadg1dffdbarxofc0ahvifsn.xn--p1ai/okn-map-v2.html" target="_blank" rel="noopener noreferrer">Найти на карте ОКН Курской области</a>
                </div>
            </div>
        </div>
    </div>

    <script>
    const DATA = [
        {id:1, name:'Сергиево-Казанский собор', status:'federal', type:'temple', address:'ул. Горького, 27', place:'Курск', years:'1752–1778', year:1752, coords:[36.196633, 51.735557], egrkn:'461410053730006', photo:'/assets/каталог-окн/sergievo-kazansky.webp', link:'', desc:'Шедевр елизаветинского барокко — двухэтажный одноглавый храм школы Растрелли с синими ребристыми куполами и золотыми звёздами. Строили его Исидор Мошнин и его жена Агафья — родители преподобного Серафима Саровского; по житийному преданию, семилетний Прохор упал со строящейся колокольни собора и остался невредим. С 1833 года, после переноса архиерейской кафедры из Белгорода, — кафедральный собор Курска.', fact:'14 июня 1787 года храм посещала императрица Екатерина II, следовавшая через Курск из Крыма.'},
        {id:2, name:'Ансамбль Знаменского монастыря', status:'federal', type:'temple', address:'ул. Луначарского, 4, 6', place:'Курск', years:'XIX век (ансамбль)', year:1800, coords:[36.192579, 51.727671], egrkn:'461420062640006', photo:'/assets/каталог-окн/znamensky-monastyr.webp', link:'', desc:'Мужской монастырь основан в 1613 году — один из старейших в Курской области. Отсюда ежегодно с 1618 года совершается крестный ход с иконой «Знамение» в Коренную пустынь. Знаменский собор вместе с колокольней, Архиерейским домом и башней ограды образует ядро исторической Курской крепости.', fact:'В 2026 году утверждены предметы охраны башни ограды — единственной сохранившейся башни каменной ограды, возведённой по указу царя Алексея Михайловича.'},
        {id:3, name:'Архиерейский дом Знаменского монастыря', status:'federal', type:'civil', address:'ул. Луначарского, 6', place:'Курск', years:'1816–1826', year:1816, coords:[36.191554, 51.727637], egrkn:'461410062640026', photo:'', link:'', desc:'Каменный дом архиерея в ансамбле Знаменского монастыря. Включён в утверждённую объединённую зону охраны памятников исторического центра Курска (2021) в числе объектов федерального значения.', fact:'Входит в ядро Курской крепости вместе с собором, башней ограды и Братским корпусом.'},
        {id:4, name:'Воскресенская церковь Знаменского монастыря', status:'regional', type:'temple', address:'ул. Луначарского, 4а', place:'Курск', years:'XVIII век', year:1750, coords:[36.193261, 51.727249], egrkn:'461410415910005', photo:'', link:'', desc:'Барочная церковь в ансамбле Знаменского монастыря, объект культурного наследия регионального значения. Входит в утверждённую объединённую зону охраны памятников исторического центра Курска (2021).', fact:'Входит в ядро Курской крепости вместе с собором, Архиерейским домом и башней ограды.'},
        {id:5, name:'Братский корпус Знаменского монастыря', status:'regional', type:'civil', address:'ул. Луначарского, 8, лит. Б2', place:'Курск', years:'XIX век', year:1850, coords:[36.192688, 51.726733], egrkn:'461711069370005', photo:'', link:'', desc:'Корпус келий XIX века в составе ансамбля Знаменского монастыря. В 2026 году утверждён предмет охраны: в прежнем виде будут восстановлены арочные окна, карнизы и историческая планировка здания.', fact:'Реставрация корпуса — часть программы возрождения исторического центра Курска.'},
        {id:6, name:'Здание окружного суда', status:'regional', type:'civil', address:'ул. Луначарского, 8, лит. В7', place:'Курск', years:'вторая половина XIX века', year:1860, coords:[36.194159, 51.727343], egrkn:'461711274780005', photo:'', link:'', desc:'Здание второй половины XIX века в квартале Знаменского монастыря. Предмет охраны (2026) фиксирует симметричный фасад, декоративные элементы и подлинные детали интерьеров — металлические ограждения, пилястры и историческую плитку.', fact:'Предмет охраны утверждён одновременно с Братским корпусом и башней ограды монастыря.'},
        {id:7, name:'Здание Дворянского собрания (Дом офицеров)', status:'federal', type:'civil', address:'ул. Сонина, 4', place:'Курск', years:'1877', year:1877, coords:[36.192000, 51.726010], egrkn:'461410053820006', photo:'', link:'', desc:'Построено для курского дворянства; на аттике главного фасада — выложенные из точёного кирпича цифры «1877». После революции — Дом Красной Армии, позднее Дом офицеров; в 1963 году здесь открылся музей Курской битвы. Сгорело в 1943-м, восстановлено к началу 1960-х; сегодня — Свиридовский центр искусств Курской филармонии.', fact:'Фигурные пилястры, арочные перемычки с замковыми камнями, гербовые ниши и балкон с кирпичными столбиками закреплены предметом охраны.'},
        {id:8, name:'Здание Горсовета', status:'regional', type:'civil', address:'ул. Ленина, 1', place:'Курск', years:'1957', year:1957, coords:[36.193098, 51.731829], egrkn:'461410051540005', photo:'', link:'', desc:'Административное здание на Красной площади по повторно применяемому проекту; оформление фасада и зала заседаний выполнил скульптор В. А. Дмитриев. Вместе с гостиницей «Центральная» образует единый архитектурный ансамбль начала улицы Ленина.', fact:'Градоформирующая доминанта центра города — участвует в панорамах Красной площади и улицы Ленина.'},
        {id:9, name:'Дом Советов', status:'regional', type:'civil', address:'Красная площадь, 1', place:'Курск', years:'1939–1948', year:1939, coords:[36.194164, 51.730869], egrkn:'461410361810005', photo:'/assets/каталог-окн/dom-sovetov.webp', link:'', desc:'Строился с 1939 года по проекту курского архитектора Алексея Шуклина, завершён к 30-летию Октября. Классицистическая колоннада и парадный зал с лепниной; здесь торжественно принимали маршала Рокоссовского, космонавта Титова и композитора Свиридова. Сегодня — администрация Курской области.', fact:'Проект оказался удачным настолько, что по нему в 1956 году построили Дом Советов в Красноярске; в 1947 году авторы получили республиканскую премию.'},
        {id:10, name:'Здание Дворянского земельного и Крестьянского поземельного банков', status:'regional', type:'civil', address:'ул. Ленина, 83', place:'Курск', years:'1912–1913', year:1912, egrkn:'462011364050005', photo:'/assets/каталог-окн/bank-lenina83.webp', link:'', desc:'Здание курских отделений Дворянского земельного и Крестьянского поземельного банков построено в 1912–1913 годах по проекту симбирского гражданского инженера Фёдора Ливчака; строительные работы вёл инженер-архитектор П. В. Кикин, лепнину исполнил Л. О. Бенш. В 1920-е здесь работал губком, в 1941-м размещался штаб полка народного ополчения; с 1946 года здание занимает Госбанк — ныне Банк России.', fact:'Майоликовые украшения фасада, включая два герба Курской губернии, выполнены в гончарной мастерской «Абрамцево» Саввы Мамонтова.'},
        {id:11, name:'Здание гостиницы «Центральная»', status:'regional', type:'civil', address:'ул. Ленина, 2', place:'Курск', years:'1938', year:1938, coords:[36.192197, 51.731682], egrkn:'461410361830005', photo:'', link:'', desc:'Сталинский ампир на Красной площади; вместе со зданием Горсовета образует единый ансамбль начала улицы Ленина. Предмет охраны утверждён приказом Управления по охране ОКН № 3а от 18.01.2016.', fact:'Работы во внутреннем помещении бывшего ресторана «Центральный» велись под лицензией Минкультуры с сохранением исторического облика фасада.'},
        {id:12, name:'Здание манежа (театра) — КТЦ им. Щепкина', status:'regional', type:'culture', address:'ул. Дзержинского, 51', place:'Курск', years:'1820, 1886', year:1820, coords:[36.177492, 51.724866], egrkn:'461410056150005', photo:'', link:'', desc:'Манеж 1820 года по проекту Карла Гофмана — автора усадьбы «Марьино» — предназначался для учения полковых лошадей. После пожара городского театра (1875) здание передали театральной дирекции; открылся театр имени М. С. Щепкина. Ныне — концертно-творческий центр.', fact:'В 2024–2025 годах шла реставрация фасада: под слоем штукатурки обнаружились дополнительные дефекты кирпичных стен.'},
        {id:13, name:'Воскресенско-Ильинская церковь', status:'regional', type:'temple', address:'ул. Ленина, 11', place:'Курск', years:'1768', year:1768, coords:[36.193648, 51.733538], egrkn:'461410383390005', photo:'', link:'', desc:'Каменный храм Илии Пророка 1768 года на месте Божедомского монастыря; после слома собора Знаменского монастыря получил его престол и до 1833 года был главным храмом города. В приходе деревянного предшественника этого храма крестили Прохора Мошнина — будущего Серафима Саровского.', fact:'В 1904–1907 годах храм реставрировал архитектор строительного отделения Курского губернского правления Б. А. Альберти.'},
        {id:14, name:'Храм Троицы Живоначальной (Нижний)', status:'federal', type:'temple', address:'ул. Гайдара, 30', place:'Курск', years:'1742', year:1742, coords:[36.186888, 51.720693], egrkn:'461410054020006', photo:'', link:'', desc:'Двухэтажный каменный храм на месте Троицкого монастыря, основанного по грамоте Бориса Годунова (1597). Постановлением Совмина РСФСР 1960 года признан памятником архитектуры республиканского значения. Реставрация 2015–2018 годов вернула облик фасадов, фундамента и глав.', fact:'В советские годы, после ремонта 1989 года, в здании работал планетарий.'},
        {id:15, name:'Никитская церковь (Успенско-Никитская)', status:'local', type:'temple', address:'ул. Карла Маркса, 48', place:'Курск', years:'1846', year:1846, coords:[36.188457, 51.755349], egrkn:'461410386000005', photo:'', link:'', desc:'Кладбищенский храм на Никитском кладбище, возведён в русско-византийском стиле по типовому проекту Константина Тона, с трёхъярусной шатровой колокольней. Статус памятника архитектуры местного значения присвоен решением облисполкома 16.02.1989.', fact:'Среди убранства — четырёхрядный иконостас и масляная роспись по трафарету начала XX века.'},
        {id:16, name:'Никитское кладбище г. Курска', status:'regional', type:'culture', address:'ул. К. Маркса, 48', place:'Курск', years:'XVIII–XX вв.', year:1780, coords:[36.185843, 51.755836], egrkn:'461610556930005', photo:'', link:'', desc:'Старейшее кладбище города, включённое в Единый реестр как объект культурного наследия регионального значения. На территории — могилы знаменитых курян и памятники надгробной архитектуры XVIII–XX веков.', fact:'Кладбищенская Никитская церковь была перенесена сюда в 1788 году из центра города и перезаложена заново.'},
        {id:17, name:'Ахтырская церковь (Успенско-Ахтырская)', status:'regional', type:'temple', address:'Ахтырский пер., 7А', place:'Курск', years:'1736', year:1736, coords:[36.195054, 51.751637], egrkn:'461410142920005', photo:'', link:'', desc:'Один из старейших храмов города, построен предположительно в 1736 году «за приказами», у Московских ворот; изначально был кладбищенским. В 2006–2009 годах воссоздан в первозданном виде: снесён советский второй этаж, главный четверик надстроен, восстановлены глава и шатёр колокольни.', fact:'Работы велись по федеральной программе «Культура России 2006–2011 гг.».'},
        {id:18, name:'Палаты бояр Ромодановских (дом купца Хлопонина)', status:'federal', type:'civil', address:'ул. Пионеров, 6', place:'Курск', years:'середина XVII века', year:1650, coords:[36.185936, 51.720537], egrkn:'461410054780006', photo:'/assets/каталог-окн/palaty-romodanovskih.webp', link:'', desc:'Самое древнее каменное гражданское здание Курска — образец каменного строительства середины XVII века на юге России. Долгое время считалось «палатами воевод Ромодановских», но историки доказали: дом принадлежал купцу Хлопонину. С 1993 года здесь — музей археологии.', fact:'В начале XX века курское дворянство выкупило палаты для музея в честь 300-летия Дома Романовых.'},
        {id:19, name:'Дом казначея', status:'regional', type:'civil', address:'ул. Радищева, 16', place:'Курск', years:'конец XVIII века', year:1785, coords:[36.190035, 51.731700], egrkn:'461410057840005', photo:'', link:'', desc:'Одно из первых каменных гражданских строений Курска, построенное по типовому проекту в рамках градостроительного плана 1782 года, утверждённого Екатериной II. Небольшой двухэтажный дом в стиле классицизма с рустом и пилястрами; здесь жил чиновник, ведавший городской казной.', fact:'Окна первого этажа меньше окон второго — стекло было дорогим, а первый этаж отводился хозяйству.'},
        {id:20, name:'Здание железнодорожного вокзала', status:'regional', type:'civil', address:'Привокзальная площадь, 1', place:'Курск', years:'1949–1952', year:1949, coords:[36.227736, 51.749987], egrkn:'461410365560005', photo:'/assets/каталог-окн/vokzal.webp', link:'', desc:'Вокзал-памятник Курской битве ленинградского архитектора Игоря Явейна: фасад украшают 46 скульптур воинов различных родов войск и тружеников тыла, интерьеры — рельефная карта сражения и орден Отечественной войны I степени. Открыт 12 августа 1952 года.', fact:'В августе 2023 года здание пострадало от атаки БПЛА; восстановительные работы завершились в 2025 году.'},
        {id:21, name:'Жилой дом с типографией (дом Переплетенко)', status:'regional', type:'civil', address:'ул. М. Горького, 26', place:'Курск', years:'вторая половина XIX века', year:1860, coords:[36.195789, 51.735058], egrkn:'461410160660005', photo:'', link:'', desc:'Дом, где с 1896 года работал издатель и владелец книжного магазина Андрей Переплетенко — автор серии почтовых открыток с видами старого Курска; здесь же размещалась типолитография братьев Ваниных. Признан объектом культурного наследия регионального значения в 2013 году.', fact:'Благодаря открыткам Переплетенко сохранились виды улиц, площадей и садов Курска, исчезнувшие навсегда.'},
        {id:22, name:'Усадьба Барятинских «Марьино»', status:'federal', type:'estate', address:'пос. Марьино, ул. Центральная, 1', place:'Рыльский район', years:'XIX–XX века', year:1811, coords:[34.942356, 51.586558], egrkn:'461520002300006', photo:'/assets/каталог-окн/marino.webp', link:'', desc:'Дворцово-парковый комплекс, основанный князем И. И. Барятинским в 1811–1820 годах по проекту К. И. Гофмана — одна из красивейших усадеб русской провинции. В ЕГРОКН включена распоряжением Правительства РФ (2015) с пообъектным составом из 16 памятников. На окраине имения сохранились палаты гетмана Мазепы.', fact:'Имение названо в честь двух жён князя — Марии Франциски Деттон и Марии Фёдоровны Келлер.'},
        {id:23, name:'Рыльский Свято-Николаевский монастырь', status:'federal', type:'temple', address:'с. Пригородняя Слободка, ул. Мирная, 2', place:'Рыльский район', years:'1505 — первое упоминание', year:1505, coords:[34.693501, 51.584122], egrkn:'461520236820006', photo:'', link:'', desc:'Монастырь на холме над рекой Рыло напротив Рыльска; впервые упомянут в 1505 году — один из древнейших на Курской земле. Каменные храмы XVIII века строились на вклады рыльских купцов: Крестовоздвиженский (1733), Троицкий (1747) и Никольский (1757) — ныне соборный.', fact:'Обитель стоит на противоположном от города берегу реки Рыло, у села Пригородняя Слободка.'},
        {id:24, name:'Успенский собор', status:'federal', type:'temple', address:'ул. Свердлова, 7', place:'Рыльск', years:'1797–1811', year:1797, coords:[34.687082, 51.574684], egrkn:'461410128470006', photo:'/assets/каталог-окн/rylsk-uspensky.webp', link:'', desc:'Главный храм Рыльска, возведённый на средства купца первой гильдии Ивана Филимонова в стиле классицизма: четверик со скруглёнными углами, четырьмя портиками и четырёхъярусной колокольней высотой около 56 м. С 1840 года — кафедральный собор; под государственной охраной с 1960 года (постановление Совмина РСФСР № 1327).', fact:'К 1822 году по образцу собора в Рыльске построили Покровскую церковь, полностью повторившую его композицию.'},
        {id:25, name:'Курская Коренная Рождества Пресвятой Богородицы пустынь', status:'regional', type:'temple', address:'м. Свобода, ул. Советская, 40', place:'Золотухинский район', years:'1597', year:1597, egrkn:'461721311960005', photo:'/assets/каталог-окн/korennaya-pustyn.webp', link:'', desc:'Монастырь основан по указу царя Фёдора Иоанновича на месте явления Курской Коренной иконы «Знамение» — главной святыни Курского края. Собор Рождества Богородицы возведён в 1852–1860 годах по плану, поступившему из канцелярии графа П. А. Клейнмихеля (на этом месте стояла каменная церковь 1703 года), разрушен после закрытия обители в 1923-м и воссоздан к 2009 году. Патриарх Алексий II назвал обитель третьим духовным центром России.', fact:'Отсюда ежегодно с 1618 года начинается крестный ход с иконой «Знамение»; с 2001 года возрождена и Коренская ярмарка.'},
        {id:26, name:'Храм Иоакима и Анны', status:'regional', type:'temple', address:'с. Долгое', place:'Золотухинский район', years:'1852', year:1852, egrkn:'461610561200015', photo:'', link:'', desc:'Пятикупольный храм в русско-византийском стиле по образцовому проекту Константина Тона, построенный на средства мещанина И. А. Воронина, с трапезной и трёхъярусной шатровой колокольней. Разрушенные в 1930-е малые купола восстановлены к 2008 году.', fact:'К тысячелетию Крещения Руси (1988) храм был возвращён верующим и вновь освящён.'},
        {id:27, name:'Усадьба «Моква» (парк и постройки Нелидовых)', status:'federal', type:'estate', address:'д. 1-я Моква, ул. Парковая, 6', place:'Курский район', years:'конец XVIII — XX век', year:1790, coords:[36.095927, 51.712748], egrkn:'461420145380006', photo:'', link:'', desc:'Усадебный комплекс курского губернатора А. И. Нелидова: английский парк на базе древних дубрав вдоль Сейма, система прудов и главный дом в стиле «николаевской готики». Исторический статус — памятник истории и архитектуры республиканского значения; сегодня на территории санаторий, двухсотлетняя дубрава сохранилась.', fact:'Спасская церковь усадьбы была взорвана в 1969 году — на её месте построен профилакторий.'}
    ];
    const REGISTRY = __REGISTRY_JSON__;
    const STATUS_LABEL = {federal:'федерального значения', regional:'регионального значения', local:'местного значения', registry:'из реестра ЕГРОКН'};
    const REG_STATUS = {f:'федерального значения', r:'регионального значения', m:'местного значения'};
    const RSK_MSG = {
        identified: 'Статус «выявленный объект» присваивается до включения в единый государственный реестр, поэтому в ЕГРОКН таких записей нет. Перечень выявленных объектов ведёт Управление по государственной охране ОКН Курской области — он отмечен на карте ОКН (страница «Карта»).',
        lost: 'Утраченные объекты исключаются из реестра ЕГРОКН, поэтому в каталоге их нет. Перечень утраченных объектов ведёт Управление по государственной охране ОКН Курской области — он отмечен на карте ОКН (страница «Карта»).',
        nostatus: 'Категория «без статуса» на карте РСК обозначает объекты без установленной категории охраны; в ЕГРОКН среди объектов Курской области таких записей нет.'
    };
    const TYPE_LABEL = {temple:'Храмы и монастыри', estate:'Усадьбы и парки', civil:'Гражданская архитектура', culture:'Культура и память'};
    const state = {q:'', status:'all', type:'all', sort:'name', limit:300};

    function esc(s) { return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;'); }

    function visible() {
        const q = state.q.trim().toLowerCase();
        const hit = s => !q || String(s).toLowerCase().includes(q);
        let list = [];
        if (state.status === 'registry') {
            list = REGISTRY.filter(o => (state.type === 'all' || o.t === state.type)
                && (hit(o.n) || hit(o.a) || hit(o.r)));
        } else {
            list = DATA.filter(o => (state.status === 'all' || o.status === state.status)
                && (state.type === 'all' || o.type === state.type)
                && (hit(o.name) || hit(o.address) || hit(o.place) || hit(o.years) || hit(o.egrkn)));
            if (state.status === 'all') {
                const reg = REGISTRY.filter(o => (state.type === 'all' || o.t === state.type)
                    && (hit(o.n) || hit(o.a) || hit(o.r)));
                list = list.concat(reg);
            } else if (!RSK_MSG[state.status]) {
                const skey = state.status === 'federal' ? 'f' : state.status === 'regional' ? 'r' : 'm';
                const reg = REGISTRY.filter(o => o.s === skey
                    && (state.type === 'all' || o.t === state.type)
                    && (hit(o.n) || hit(o.a) || hit(o.r)));
                list = list.concat(reg);
            }
        }
        if (state.sort === 'name') list.sort((a,b) => String(a.name || a.n).localeCompare(String(b.name || b.n), 'ru'));
        if (state.sort === 'year') list.sort((a,b) => (a.year || 9999) - (b.year || 9999));
        if (state.sort === 'year-desc') list.sort((a,b) => (b.year || 0) - (a.year || 0));
        return list;
    }

    function cardHtml(o) {
        if (o.n) {
            return '<article class="card" data-id="r' + o.i + '">' +
                '<div class="card-media"><div class="letter">' + esc(String(o.n).charAt(0)) + '</div>' +
                '<span class="badge registry st-' + (o.s || 'u') + '" title="' + esc(REG_STATUS[o.s] || 'категория не указана') + '">ЕГРОКН · ' + (o.s === 'f' ? 'Ф' : o.s === 'r' ? 'Р' : o.s === 'm' ? 'М' : '—') + '</span></div>' +
                '<div class="card-body"><h3>' + esc(o.n) + '</h3>' +
                '<p class="card-meta">' + esc(o.a) + '</p>' +
                '<p class="card-meta"><span class="card-type">' + esc(o.v || 'Объект культурного наследия') + '</span></p>' +
                '</div></article>';
        }
        const media = o.photo
            ? '<img src="' + esc(o.photo) + '" alt="' + esc(o.name) + '" loading="lazy">'
            : '<div class="letter">' + esc(o.name.charAt(0)) + '</div>';
        return '<article class="card" data-id="' + o.id + '">' +
            '<div class="card-media">' + media +
            '<span class="badge ' + o.status + '">' + STATUS_LABEL[o.status] + '</span></div>' +
            '<div class="card-body"><h3>' + esc(o.name) + '</h3>' +
            '<p class="card-meta">' + esc(o.address) + ' · ' + esc(o.place) + '</p>' +
            '<p class="card-meta"><span class="card-type">' + TYPE_LABEL[o.type] + '</span> · ' + esc(o.years) + '</p>' +
            '</div></article>';
    }

    function render() {
        const list = visible();
        const shown = list.slice(0, state.limit);
        document.getElementById('cards').innerHTML = shown.map(cardHtml).join('');
        const info = document.getElementById('results-info');
        if (!list.length && RSK_MSG[state.status]) {
            info.textContent = 'Нет объектов с этим статусом в реестре ЕГРОКН. ' + RSK_MSG[state.status];
        } else {
            const extra = list.length > shown.length ? ' · показаны первые ' + shown.length + ' — нажмите «Показать ещё»' : '';
            info.textContent = 'Найдено объектов: ' + list.length + ' из ' + (DATA.length + REGISTRY.length) + extra;
        }
        document.getElementById('load-more').style.display = list.length > shown.length ? 'inline-block' : 'none';
    }

    function stats() {
        const n = k => DATA.filter(o => o.status === k).length;
        const rn = s => REGISTRY.filter(o => o.s === s).length;
        document.getElementById('stat-total').textContent = 'Объектов в каталоге: ' + (DATA.length + REGISTRY.length);
        document.getElementById('stat-federal').textContent = 'Федеральных: ' + (n('federal') + rn('f'));
        document.getElementById('stat-regional').textContent = 'Региональных: ' + (n('regional') + rn('r'));
        document.getElementById('stat-local').textContent = 'Местных: ' + (n('local') + rn('m'));
        document.getElementById('stat-registry').textContent = 'Из реестра ЕГРОКН: ' + REGISTRY.length;
    }

    document.getElementById('search').addEventListener('input', e => { state.q = e.target.value; state.limit = 300; render(); });
    document.getElementById('status-chips').addEventListener('click', e => {
        const b = e.target.closest('.chip'); if (!b) return;
        document.querySelectorAll('#status-chips .chip').forEach(c => c.classList.remove('active'));
        b.classList.add('active');
        state.status = b.dataset.status; state.limit = 300; render();
    });
    document.getElementById('type-filter').addEventListener('change', e => { state.type = e.target.value; state.limit = 300; render(); });
    document.getElementById('load-more').addEventListener('click', () => { state.limit += 500; render(); });
    document.getElementById('sort').addEventListener('change', e => { state.sort = e.target.value; state.limit = 300; render(); });

    const backdrop = document.getElementById('modal-backdrop');
    function openModal(id) {
        const rid = String(id);
        if (rid.charAt(0) === 'r') { openRegistryModal(rid.slice(1)); return; }
        const o = DATA.find(x => String(x.id) === rid); if (!o) return;
        const hero = document.getElementById('modal-hero');
        hero.style.backgroundImage = o.photo ? 'url("' + o.photo + '")' : 'linear-gradient(135deg, #a897e8, #8f7ed6)';
        hero.classList.toggle('no-photo', !o.photo);
        const badge = document.getElementById('modal-badge');
        badge.className = 'badge ' + o.status;
        badge.textContent = 'Объект культурного наследия ' + STATUS_LABEL[o.status];
        document.getElementById('modal-title').textContent = o.name;
        document.getElementById('modal-sub').textContent = o.place + ' · ' + TYPE_LABEL[o.type];
        document.getElementById('prop-status').textContent = STATUS_LABEL[o.status];
        document.getElementById('prop-address').textContent = o.address;
        document.getElementById('prop-years').textContent = o.years;
        document.getElementById('prop-egrkn').textContent = o.egrkn || '—';
        document.getElementById('modal-desc').textContent = o.desc;
        document.getElementById('modal-fact').textContent = 'Знаете ли вы? ' + o.fact;
        document.getElementById('modal-fact').style.display = '';
        document.getElementById('modal-yandex').href = o.coords
            ? 'https://yandex.ru/maps/?pt=' + o.coords[0] + '%2C' + o.coords[1] + '&z=17'
            : 'https://yandex.ru/maps/?text=' + encodeURIComponent(o.place + ', ' + o.address);
        backdrop.classList.add('open');
        document.body.style.overflow = 'hidden';
    }
    function openRegistryModal(oid) {
        const o = REGISTRY.find(x => String(x.i) === oid); if (!o) return;
        const hero = document.getElementById('modal-hero');
        hero.style.backgroundImage = 'linear-gradient(135deg, #a897e8, #8f7ed6)';
        hero.classList.add('no-photo');
        const badge = document.getElementById('modal-badge');
        badge.className = 'badge registry st-' + (o.s || 'u');
        badge.textContent = 'Объект культурного наследия ' + (REG_STATUS[o.s] || 'категория не указана');
        document.getElementById('modal-title').textContent = o.n;
        document.getElementById('modal-sub').textContent = o.v || 'Объект культурного наследия';
        document.getElementById('prop-status').textContent = REG_STATUS[o.s] || 'категория не указана';
        document.getElementById('prop-address').textContent = o.a;
        document.getElementById('prop-years').textContent = '—';
        document.getElementById('prop-egrkn').textContent = o.r || '—';
        document.getElementById('modal-desc').textContent = 'Публичные сведения об объекте предоставлены официальным дампом ЕГРОКН (версия 70 от 30.10.2026). Подробное описание будет добавлено при наполнении каталога.';
        document.getElementById('modal-fact').style.display = 'none';
        document.getElementById('modal-yandex').href = o.c
            ? 'https://yandex.ru/maps/?pt=' + o.c[0] + '%2C' + o.c[1] + '&z=17'
            : 'https://yandex.ru/maps/?text=' + encodeURIComponent(o.a);
        backdrop.classList.add('open');
        document.body.style.overflow = 'hidden';
    }
    function closeModal() {
        backdrop.classList.remove('open');
        document.body.style.overflow = '';
    }
    document.getElementById('cards').addEventListener('click', e => {
        const card = e.target.closest('.card'); if (!card) return;
        openModal(card.dataset.id);
    });
    document.getElementById('modal-close').addEventListener('click', closeModal);
    backdrop.addEventListener('click', e => { if (e.target === backdrop) closeModal(); });
    document.addEventListener('keydown', e => { if (e.key === 'Escape') closeModal(); });

    stats();
    render();
    </script>
"""

# --- Каталог-стили: ТОЛЬКО новое, без переопределения фирменных блоков ---
CSS = r"""
        /* === Электронный каталог ОКН === */
        .header p.header-sub { font-size: 1.05rem; max-width: 840px; margin: 0 auto; }
        .dev-note { background: #fff4db; border-left: 4px solid #e0a427; border-radius: 12px; padding: 16px 20px; margin: 0 0 30px; }
        .dev-note a { color: #8a6412; font-weight: 700; }
        .stats { display: flex; gap: 12px; justify-content: center; flex-wrap: wrap; margin-top: 24px; }
        .stat-chip { background: rgba(255, 255, 255, 0.92); border-radius: 50px; padding: 10px 22px; font-weight: 700; color: var(--primary-dark); font-size: 0.95rem; }
        .stat-chip--federal { color: #c62b52; }
        .stat-chip--regional { color: #0e9e94; }
        .stat-chip--local { color: #b57e17; }
        .stat-chip--registry { color: #5a6fd6; }
        .badge.registry { color: #5a6fd6; }
        .badge.st-f { color: #c62b52; }
        .badge.st-r { color: #0e9e94; }
        .badge.st-m { color: #b57e17; }
        .badge.st-u { color: #5a6fd6; }
        .load-more-wrap { text-align: center; margin: -6px 0 28px; }
        .load-more-wrap .chip { padding: 12px 28px; font-size: 0.95rem; }
        .header-actions { margin-top: 24px; }
        .header-actions .law-link { margin-top: 0; background: #ffffff; color: var(--primary-dark); }
        .header-actions .law-link:hover { transform: translateY(-3px); }

        .toolbar { background: white; border-radius: 20px; padding: 20px 22px; box-shadow: var(--shadow-strong); display: flex; flex-direction: column; gap: 14px; }
        .toolbar .search-box input { width: 100%; padding: 13px 22px; border: 2px solid #e8e3f5; border-radius: 50px; font: inherit; outline: none; transition: var(--transition); box-sizing: border-box; }
        .toolbar .search-box input:focus { border-color: var(--primary); box-shadow: 0 0 0 4px rgba(143, 126, 214, 0.15); }
        .toolbar-row { display: flex; gap: 14px; flex-wrap: wrap; align-items: center; justify-content: space-between; }
        .status-chips { display: flex; gap: 8px; flex-wrap: wrap; }
        .chip { padding: 10px 18px; border-radius: 50px; border: 2px solid #e8e3f5; background: #fff; cursor: pointer; font-weight: 700; font-size: 0.9rem; color: #4b4659; transition: var(--transition); font-family: 'Montserrat', sans-serif; }
        .chip:hover { border-color: var(--primary-light); color: var(--primary-dark); }
        .chip.active { background: linear-gradient(135deg, var(--primary) 0%, var(--primary-dark) 100%); color: #fff; border-color: transparent; }
        .toolbar-selects { display: flex; gap: 10px; flex-wrap: wrap; margin-left: auto; }
        .toolbar select { padding: 11px 16px; border: 2px solid #e8e3f5; border-radius: 50px; font: inherit; background: #fff; color: #4b4659; cursor: pointer; outline: none; }
        .toolbar select:focus { border-color: var(--primary); }
        .results-info { text-align: center; color: rgba(255, 255, 255, 0.95); font-weight: 700; margin: 16px 0 20px; text-shadow: 0 1px 3px rgba(0, 0, 0, 0.2); }
        .cards { display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 25px; margin-bottom: 30px; }
        .card { background: #fff; border-radius: 18px; overflow: hidden; box-shadow: var(--shadow); cursor: pointer; transition: var(--transition); display: flex; flex-direction: column; }
        .card:hover { transform: translateY(-8px); box-shadow: var(--shadow-hover); }
        .card-media { height: 190px; position: relative; overflow: hidden; background: linear-gradient(135deg, var(--primary-light) 0%, var(--primary) 100%); }
        .card-media img { width: 100%; height: 100%; object-fit: cover; display: block; transition: transform 0.4s ease; }
        .card:hover .card-media img { transform: scale(1.06); }
        .card-media .letter { position: absolute; inset: 0; display: flex; align-items: center; justify-content: center; font-size: 64px; font-weight: 800; color: rgba(255, 255, 255, 0.85); font-family: 'Montserrat', sans-serif; }
        .badge { position: absolute; top: 12px; left: 12px; background: rgba(255, 255, 255, 0.95); border-radius: 50px; padding: 6px 14px; font-size: 0.75rem; font-weight: 800; box-shadow: 0 2px 6px rgba(0, 0, 0, 0.12); z-index: 2; }
        .badge.federal { color: #c62b52; }
        .badge.regional { color: #0e9e94; }
        .badge.local { color: #b57e17; }
        .card-body { padding: 18px 20px 20px; flex: 1; }
        .card-body h3 { margin: 0 0 8px; color: var(--primary-dark); font-size: 1.05rem; line-height: 1.35; }
        .card-meta { margin: 0 0 6px; font-size: 0.85rem; color: #777; line-height: 1.5; }
        .card-type { color: var(--primary-dark); font-weight: 700; }

        .modal-backdrop { position: fixed; inset: 0; background: rgba(30, 25, 50, 0.55); backdrop-filter: blur(4px); z-index: 2000; display: none; padding: 30px 16px; overflow-y: auto; }
        .modal-backdrop.open { display: block; }
        .modal { background: #fff; border-radius: 20px; max-width: 860px; width: 100%; margin: 0 auto; overflow: hidden; box-shadow: 0 20px 60px rgba(0, 0, 0, 0.3); }
        .modal-hero { height: 340px; position: relative; background-size: cover; background-position: center; background-color: #f2f0fa; }
        .modal-hero.no-photo { background: linear-gradient(135deg, var(--primary-light) 0%, var(--primary) 100%); }
        .modal-hero .badge { font-size: 0.85rem; }
        .modal-close { position: absolute; top: 14px; right: 14px; width: 40px; height: 40px; border-radius: 50%; background: rgba(255, 255, 255, 0.92); border: none; cursor: pointer; font-size: 18px; font-weight: 700; color: #4b4659; transition: var(--transition); }
        .modal-close:hover { background: #fff; color: var(--secondary); }
        .modal-body { padding: 28px 32px 32px; }
        .modal-body h2 { color: var(--primary-dark); margin: 0 0 6px; font-size: 1.6rem; }
        .modal-sub { color: #888; font-size: 0.95rem; margin: 0 0 18px; }
        .props { display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 12px; margin: 18px 0; }
        .prop { background: #f8f9fa; border-radius: 12px; padding: 12px 16px; }
        .prop b { display: block; color: var(--primary-dark); font-size: 0.78rem; margin-bottom: 3px; }
        .prop span { font-size: 0.95rem; }
        .modal-body .desc { line-height: 1.7; margin: 12px 0; }
        .modal-body .fact { background: #f1eefc; border-left: 4px solid var(--primary); border-radius: 12px; padding: 14px 18px; margin: 16px 0 4px; font-size: 0.95rem; }
        .modal-links { display: flex; gap: 12px; flex-wrap: wrap; margin-top: 22px; }
        .modal-links a { display: inline-block; background: linear-gradient(135deg, var(--primary) 0%, var(--primary-dark) 100%); color: #fff; padding: 12px 22px; border-radius: 50px; text-decoration: none; font-weight: 600; transition: var(--transition); box-shadow: var(--shadow); }
        .modal-links a:hover { transform: translateY(-3px); box-shadow: var(--shadow-hover); }

        .sources { background: white; border-radius: 20px; padding: 30px; box-shadow: var(--shadow-strong); }
        .sources-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 18px; margin-top: 20px; }
        .source-card { background: #f8f9fa; border-left: 4px solid var(--primary); border-radius: 12px; padding: 18px 20px; }
        .source-card h3 { color: var(--primary-dark); margin: 0 0 8px; font-size: 1.05rem; }
        .source-card p { font-size: 0.9rem; color: #555; margin: 0 0 12px; }
        .source-card a { color: var(--primary-dark); font-weight: 700; text-decoration: none; border-bottom: 2px solid rgba(143, 126, 214, 0.35); }
        .source-card a:hover { border-bottom-color: var(--primary-dark); }
        .disclaimer { margin-top: 22px; padding: 16px 18px; background: #fff4db; border-left: 4px solid #e0a427; border-radius: 12px; font-size: 0.95rem; }
        .disclaimer a { color: #8a6412; font-weight: 700; }

        @media (max-width: 768px) {
            .toolbar-row { flex-direction: column; align-items: stretch; }
            .toolbar-selects { margin-left: 0; }
            .toolbar select { flex: 1; }
            .modal-hero { height: 220px; }
            .modal-body { padding: 20px 18px 24px; }
            .stats { gap: 8px; }
            .stat-chip { padding: 8px 16px; font-size: 0.85rem; }
        }
"""

TEMPLATE = """<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>МХ «КРЯК» — Электронный каталог ОКН Курской области</title>
    <style>
%%BASE_CSS%%

%%CATALOG_CSS%%
    </style>
<link rel="stylesheet" href="/assets/css/navigation-nowrap.css">
<link rel="stylesheet" href="/assets/css/local-fonts.css">
<link rel="stylesheet" href="/assets/css/newyear.css">
</head>
<body>
%%NAV%%
%%BODY%%
%%FOOTER%%
%%SCRIPT_FADE%%
%%SCRIPT_NAV%%
<script src="/assets/js/newyear.js" defer></script>
</body>
</html>
"""

html = (TEMPLATE
        .replace('%%BASE_CSS%%', base_css.rstrip())
        .replace('%%CATALOG_CSS%%', CSS.strip())
        .replace('%%NAV%%', nav)
        .replace('%%FOOTER%%', footer)
        .replace('%%SCRIPT_FADE%%', script_fade)
        .replace('%%SCRIPT_NAV%%', script_nav)
        .replace('%%BODY%%', BODY.strip().replace('__REGISTRY_JSON__', REGISTRY_JS)))

io.open(OUT, 'w', encoding='utf-8').write(html)
print('written', OUT, len(html), 'bytes')
print('objects in data:', html.count("{id:"))
