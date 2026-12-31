# System design / Tizim dizayni

**UZ** 27-raqamli filialda bitta mashina bo'sh. Ikki yo'lovchi bir paytda uni chaqirdi. Xarita ikkalasiga ham shu mashinani ko'rsatishi mumkin. Ammo safar faqat bittasiga tasdiqlanishi kerak. Bu savolni olti bob davomida kuzatamiz: so'rovning serverga kelishi, yukni taqsimlash, ma'lumot saqlash, cache, hodisalar va butun tizimni loyihalash.

**EN** One driver is available at branch 27. Two riders request that driver at the same time. Both maps can show the car, yet only one booking may succeed. Follow that decision from the first network request to storage, caching, event delivery and a complete system design.

## Mundarija / Contents

1. [Kompyuterdan servergacha / From computer to server](#foundations)
2. [Yuklama oshganda / Scaling the service](#scaling)
3. [Ma'lumotni saqlash / Data systems](#data)
4. [Cache va yangilik darajasi / Caching and freshness](#cache)
5. [Hodisa va xabar yetkazish / Events and messaging](#events)
6. [Dizayn suhbati va uch loyiha / Interview and three worked designs](#design)

**UZ** Har bob oxirida natijasi tekshiriladigan mashq bor. Raqamlar mashq uchun tanlangan. Ularni o'z tizimingizdan o'lchangan raqamlar bilan almashtirib, qaror qayerda o'zgarishini tekshiring.

**EN** Each chapter ends with a checkpoint. Numerical examples are design assumptions. Replace them with measurements from your own service to see when the design choice changes.

<a id="foundations"></a>

## 1. Kompyuterdan servergacha / From computer to server

### Temir va vaqt / Hardware and time

**UZ** Telefon xaritada mashinalarni ko'rsatadi. GPS nuqta yuborganda serverning network card'i baytlarni qabul qiladi. CPU ko'rsatmalarni bajaradi. RAM hozir ishlanayotgan ma'lumotni saqlaydi. SSD elektr uzilgandan keyin ham yozilgan ma'lumotni saqlashga xizmat qiladi. Oxirgi taxminiy joylashuvni tez yangilash va tasdiqlangan to'lovni saqlash ikki xil talab.

**EN** A network interface receives bytes, a CPU executes instructions, RAM holds the working set, and persistent storage retains completed writes across restarts under its durability guarantees. A map marker can tolerate losing one location update. A confirmed payment needs a recoverable record.

### OS va dastur / OS and programs

**UZ** *Operating system* (OS) har bir ishlayotgan dasturga *process*, ya'ni alohida ish muhiti beradi. *Thread* shu muhitda bajariladigan ish oqimi. OS *scheduler* orqali qaysi thread CPU'da ishlashini tanlaydi. Dastur kelgan baytlarni *socket* orqali o'qiydi. Socket - ulanish bilan ishlash uchun OS bergan interfeys. Tarmoqdan javob kutayotgan thread butun vaqt CPU ishlatishi shart emas.

**EN** A program on disk becomes a process with an address space when it runs. Threads execute within that space. The OS schedules runnable threads and exposes files and sockets through system calls. A runtime can wait for many sockets and resume work when one becomes ready. Blocking on I/O and spending time executing instructions require different remedies.

**UZ** Go'da so'rovni qabul qiladigan qismini kompilyator mashina ko'rsatmalariga aylantiradi. Java'da runtime bytecode'ni bajara oladi va tez-tez ishlatiladigan yo'llarni kompilyatsiya qilishi mumkin. Dasturchining vazifasi - til tanlashdan oldin vaqt qayerga ketayotganini topish. Agar 80 ms ning 70 ms qismi database javobini kutishga ketsa, handler hisobini ikki baravar tezlatish butun so'rovdan atigi 5 ms tejaydi.

**EN** Languages and runtimes offer different paths to executable instructions. Go commonly compiles ahead of time. A JVM can interpret bytecode and compile frequently executed paths. Profile before changing languages. If 70 ms of an 80 ms request is a database wait, halving the other 10 ms brings total latency to 75 ms.

[Operating Systems: Three Easy Pieces](https://pages.cs.wisc.edu/~remzi/OSTEP/) · [JVM structure](https://docs.oracle.com/javase/specs/jvms/se21/html/jvms-2.html)

### Bitta so'rovning yo'li / Trace one request

![DNS lookup, secure connection, request and commit](images/request.png)

**UZ** Yangi ulanishda avval *DNS* servis nomiga mos IP manzilni topadi. HTTP/2 bilan ishlaydigan misolimizda TCP ishonchli bayt oqimini ochadi. TLS serverni tekshirish va trafikni shifrlashga xizmat qiladi. Keyin client HTTP orqali `POST /rides` yuboradi. Server haydovchini band qiladi va tasdiq yuboradi. DNS javobi yoki ulanish avvaldan saqlangan bo'lsa, shu ishlarning bir qismi keyingi so'rovda takrorlanmaydi.

**EN** For a fresh HTTP/2 connection, resolve the service name, establish TCP, negotiate TLS and then send the HTTP request. A connection pool may reuse an established connection. HTTP/3 uses QUIC. If the server commits a booking but the connection drops before the response, the rider cannot infer the outcome from the timeout alone.

**UZ** **Mashq.** Tasdiq kelmadi. Client yana so'rov yuborsa-chi? Har bir band qilish urinishiga bitta *idempotency key* bering. Server kalit va natijani band qilish bilan bir transaction'da saqlaydi. Takrorlangan so'rov birinchi natijani qaytaradi. Boshqa mazmundagi so'rov shu kalitni ishlatsa, uni rad eting.

**EN** **Checkpoint.** Design a retry after a lost response. Persist a unique request key, its request fingerprint and outcome atomically with the booking. A repeated key with the same payload can return the stored outcome. A different payload with that key is a conflict.

[MDN HTTP overview](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Overview) · [HTTP semantics](https://www.rfc-editor.org/rfc/rfc9110) · [Stripe idempotent requests](https://docs.stripe.com/api/idempotent_requests)

<a id="scaling"></a>

## 2. Yuklama oshganda / Scaling the service

### Bitta katta server yoki bir nechta nusxa / Vertical and horizontal scaling

**UZ** *Vertical scaling* bir serverga ko'proq CPU yoki RAM berishdir. Bu usul bir nusxali dasturga tez yordam beradi, lekin qurilmaning chegarasi va nosozlik nuqtasi qoladi. *Horizontal scaling* bir ishni bajaradigan bir nechta nusxa ochadi. Nusxalar ortida bitta sekin database turgan bo'lsa, yana server qo'shish database navbatini uzaytirishi ham mumkin.

**EN** Vertical scaling gives one machine more capacity. Horizontal scaling distributes requests across instances. Measure where the time goes. If CPU is saturated on application servers, another instance may help. If workers are waiting on the same locked row, more workers may increase contention.

![Kubernetes application before scale-out](images/scaling-1.svg)

![Kubernetes application after scale-out](images/scaling-2.svg)

**UZ** Ikki rasmni solishtiring. *Pod* - Kubernetes ishga tushirib, boshqaradigan eng kichik birlik. Ikkinchi rasmda dastur bir necha Pod'da ishlaydi. Endi istalgan nusxa so'rovga javob bera olishi uchun umumiy holat qayerda turishini hal qilamiz.

**EN** Compare the number and placement of application Pods before and after scaling. A Pod is Kubernetes' smallest deployable unit. Replicating the application creates a new question: can any healthy replica handle the rider's next request?

Images 1-2 © The Kubernetes Authors, unchanged, [source illustrations](https://kubernetes.io/docs/tutorials/kubernetes-basics/scale/scale-intro/) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

### Load balancer va state / Load balancing and state

**UZ** *Load balancer* so'rovni sog'lom nusxalardan biriga yuboradi. *Round robin* nusxalarni navbat bilan tanlaydi. Uzoq yashovchi ulanishlar turli vaqt band bo'lsa, faol ulanishi kamroq nusxani tanlash mumkin. *Readiness check* nusxa yangi trafik olishga tayyormi, shuni tekshiradi. Deploy paytida avval yangi trafikni to'xtatib, mavjud ulanishlarga tugash uchun vaqt bering.

**EN** A load balancer selects a ready backend. Round robin works well for similar workers and similar requests. Least-connections can help with uneven connection lifetimes, although a connection count does not measure CPU cost. For a rolling deploy, stop assigning new work to the departing instance and drain existing connections.

**UZ** *State* - keyingi so'rovga kerak bo'ladigan holat. A nusxa haydovchini faqat o'z RAM'ida band qilsa, B nusxa uni bo'sh deb o'ylashi mumkin. Stateless API bandlikni umumiy database'dan tekshiradi. Chat ulanishi esa ayni process bilan bog'liq. Bunday stateful xizmatga qayta ulanish va holatni tiklash rejasi kerak.

**EN** A stateless API keeps authoritative booking state outside the individual worker. A stateful WebSocket gateway owns live connections for a while. Sticky routing may improve locality, but reconnecting to a different machine still needs a recovery path.

[Google SRE on load balancing](https://sre.google/sre-book/load-balancing-frontend/) · [Kubernetes scaling](https://kubernetes.io/docs/tutorials/kubernetes-basics/scale/scale-intro/)

### CDN va sig'im / CDN and capacity

**UZ** *CDN* statik fayl nusxasini foydalanuvchiga yaqin *edge* serverda saqlaydi. Logotip yoki versiyalangan xarita rasmi edge'dan kelishi mumkin. Haydovchining jonli joylashuvi tez o'zgaradi. Uni hamma uchun uzoq saqlash eski joylashuv yoki boshqa odamga tegishli ma'lumotni ko'rsatishi mumkin.

**EN** A content delivery network serves reusable objects from edge locations. A versioned map tile is a good candidate. Separate shared public assets from authenticated responses. If an object is missing at the edge, the first request can still reach the origin.

**UZ** **Mashq.** Peak yuklama 270 so'rov/s. Bir nusxa kerakli kechikish chegarasida 90 so'rov/s ko'taradi, deb o'lchadik. Uchta nusxa aynan 270 beradi. Bittasi o'chganda ham talabni bajarish uchun kamida to'rtta kerak. Peak kutilgandan yuqori bo'lishi yoki load teng taqsimlanmasligi uchun alohida zaxira hisoblang.

**EN** **Checkpoint.** A tested instance meets the latency target at 90 requests/s. For a peak of 270 requests/s with one instance unavailable, the minimum is `ceil(270 / 90) + 1 = 4`. This assumes even distribution and an unconstrained downstream database. Test the degraded condition under load.

[Cloudflare CDN overview](https://www.cloudflare.com/learning/cdn/what-is-a-cdn/)

<a id="data"></a>

## 3. Ma'lumotni saqlash / Data systems

### ACID va bitta haydovchi / ACID and one driver

**UZ** *Transaction* birga tasdiqlanadigan amallar guruhi. Band qilishda haydovchi holatini o'zgartirish va safar yozuvini yaratish birga bajarilishi kerak. **Atomicity** ikkala amalni birga tasdiqlaydi yoki bekor qiladi. **Consistency** saqlangan holat belgilangan qoidalarga mos bo'lishini talab qiladi. Qoidani dasturchi to'g'ri ifodalashi kerak. **Isolation** parallel ishlarning bir-biriga qanday ko'rinishini belgilaydi. **Durability** tasdiqlangan yozuvning belgilangan sozlamalar va saqlash kafolatlari doirasida tiklanishidir.

**EN** A booking changes availability and creates a ride. Atomicity commits these changes together. Consistency depends on declared invariants and correct transaction logic. Isolation governs concurrent observations. Durability makes a successfully committed change recoverable under the configured failure assumptions. A transaction boundary alone does not prevent every race at every isolation level.

**UZ** Quyidagini bo'sh PostgreSQL bazasida bitta ulanishda bajaring. Keyin `WITH` bilan boshlangan buyruqni boshqa yo'lovchi uchun ham bajaring. Birinchisi safar ID'sini qaytaradi. Ikkinchisiga bo'sh natija keladi. Bu qisqa misol haydovchini band qilish qoidasini tekshiradi. Ishlaydigan servisda 1-bobdagi takroriy so'rov kalitini ham saqlang. Dastur aynan shu holatda boshqa haydovchi qidiradi.

**EN** Run in a fresh PostgreSQL database. The conditional update claims driver 27. The insert consumes only the row actually claimed. Under PostgreSQL's default Read Committed isolation, a competing update waits as needed and rechecks the predicate. Zero inserted rows means no booking for this attempt.

```sql
CREATE TABLE drivers (
    id integer PRIMARY KEY,
    available boolean NOT NULL
);
CREATE TABLE rides (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    driver_id integer NOT NULL REFERENCES drivers,
    rider_id integer NOT NULL
);
INSERT INTO drivers VALUES (27, true);

WITH claimed AS (
    UPDATE drivers SET available = false
    WHERE id = 27 AND available
    RETURNING id
)
INSERT INTO rides (driver_id, rider_id)
SELECT id, 101 FROM claimed
RETURNING id, driver_id, rider_id;
```

[PostgreSQL transactions](https://www.postgresql.org/docs/current/tutorial-transactions.html) · [Isolation and concurrent updates](https://www.postgresql.org/docs/current/transaction-iso.html)

### Savoldan ma'lumot modeliga / Choose storage from an access pattern

| Savol / Question | Model | Qarorning narxi / Trade-off |
|---|---|---|
| Safar, haydovchi va to'lov mosmi? / Do trip, driver and charge agree? | Relational | Foreign key va transaction yordam beradi. / Keys and transactions protect related facts. |
| 27-session qayerda? / Where is session 27? | Key-value | Kalit bilan o'qish oson. Boshqa maydon bo'yicha qidiruvga index kerak. / Direct lookup is cheap. Other predicates need another access path. |
| Mashina profilini to'liq ochish / Read a whole vehicle profile | Document | Bir o'qishda ko'p maydon keladi. Takrorlangan faktlarni yangilash qiyinlashadi. / Embedding helps reads and can duplicate mutable facts. |
| Filialdagi so'nggi hodisalar / Recent events in one branch | Wide-column | Partition key va vaqt tartibini oldindan tanlaysiz. / Choose partition and ordering keys around the query. |
| Ikki bekat orasidagi bog'lanish / Connections between stops | Graph | Tugun va qirralar bo'ylab yurish qulay. / Model nodes and traverse edges along the requested path. |

**UZ** Tanlovda eng ko'p bajariladigan ikki so'rovni va buzilishi mumkin bo'lmagan bitta qoidani yozing. Masalan, profil sahifasi bir nechta hujjatdan yig'ilishi mumkin. Ikki safarga bitta haydovchini band qilib qo'yish esa biznes xatosi. Ikkinchi muammo uchun yozish paytidagi kafolat muhim.

**EN** Write down two frequent reads and one invariant. A profile assembled from several documents may cost another read. Assigning the same driver to two active trips is a correctness failure. Those two costs lead to different storage choices.

### B-tree, replica va shard / Locating a row and placing the data

![B-tree leaf containing key 27](images/btree.png)

**UZ** *B-tree index* kalitlarni tartib bilan saqlaydi. Yuqori sahifa qaysi bolaga o'tishni bildiradi. Pastdagi *leaf* mos yozuvga olib boradi. 27-raqamli haydovchining eng so'nggi safarlarini izlasak, index boshida haydovchi ID'si, undan keyin tartiblash kaliti turishi foydali. Quyidagi misolda katta safar ID'si avval chiqariladi. Har safar yozilganda index ham yangilanadi. Juda kichik jadvalda hammasini o'qish arzonroq chiqishi mumkin.

**EN** In a B-tree lookup, separators route the search down to a leaf. For the newest rides by driver, put the driver equality key first and the ordered ride ID next. A range can continue along adjacent leaves. Inspect the actual plan and row counts as data grows. An index costs space and additional writes.

```sql
CREATE INDEX rides_driver_history ON rides (driver_id, id DESC);
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, rider_id FROM rides
WHERE driver_id = 27 ORDER BY id DESC LIMIT 10;
```

**UZ** *Replication* bir xil yozuvlardan bir necha serverda nusxa saqlaydi. Asinxron replica oxirgi safarni hali olmagan bo'lishi mumkin. Tasdiqdan keyin darhol ko'rsatiladigan safarni primary'dan o'qing yoki replica yetib kelganini tekshiring. *Sharding* yozuvlarni serverlarga bo'lib beradi. Filial bo'yicha bo'lsangiz, eng band filial bitta shard'ni to'ldirishi mumkin. Har bir shard'ning o'z replica'si bo'lishi ham mumkin.

**EN** Replication copies a dataset. Sharding divides ownership of different keys. Replicas can serve tolerant reads and support failover. A shard key determines where a write lands and which queries must visit several shards. Measure skew by key. A geographic split can overload the busiest city even if average CPU looks low.

**UZ** **Mashq.** 27-filialdagi bandlikni replica bo'sh deb ko'rsatdi. Yakuniy qarorni qayerda qabul qilasiz? Primary'da yuqoridagi shartli yozuvni ishlating. Replica yoki cache haydovchini nomzod sifatida ko'rsatishi mumkin.

**EN** **Checkpoint.** A stale replica lists a driver who has already accepted a ride. Let reads nominate candidates, then use the authoritative conditional write to confirm assignment. On a conflict, try the next candidate.

[PostgreSQL B-tree](https://www.postgresql.org/docs/current/btree.html) · [PostgreSQL standby](https://www.postgresql.org/docs/current/warm-standby.html) · [MongoDB sharding](https://www.mongodb.com/docs/manual/sharding/)

<a id="cache"></a>

## 4. Cache va yangilik darajasi / Caching and freshness

### Qimmat o'qishni kamaytirish / Saving an expensive read

![Cache lookup, hit and refill on miss](images/cache.png)

**UZ** *Cache* tez-tez kerak bo'ladigan natijaning qisqa muddatli nusxasi. *Cache-aside* usulida dastur avval cache'dan qidiradi. Topsa *hit*, topmasa *miss*. Miss bo'lganda bazadan o'qiydi, nusxani cache'ga yozadi va javob beradi. 27-filial haqida bir xil 100 ta so'rovdan 90 tasi cache'da topilsa, odatiy holatda bazaga 10 ta o'qish boradi.

**EN** With cache-aside, the application owns the lookup and refill. Read-through moves that responsibility behind a cache interface. A 90% hit rate on 100 independent reads means about 10 origin reads if misses do not trigger extra work. Record both the hit rate and the latency of a miss. A failing cache must not send unlimited refill traffic to the database.

### TTL, jitter va ETag / Expiry and validation

**UZ** *TTL* nusxani qancha vaqt yangi deb ishlatish mumkinligini belgilaydi. Bir vaqtda saqlangan mingta kalitning muddati bir onda tugasa, bazaga so'rov yog'iladi. TTL'ga kichik tasodifiy farq (*jitter*) qo'shing. Masalan, 27 soniyaga 0-5 soniya qo'shsak, muddat 27-32 soniya. Bitta juda mashhur kalit uchun parallel miss'larni bitta yuklashga birlashtirish ham kerak.

**EN** Jitter spreads expiry across keys. It does little for a single hot key whose readers miss together. Coalesce concurrent refills for that key. Choose the upper TTL from the maximum tolerable staleness and include refill time in that budget.

**UZ** HTTP'da *ETag* resurs ko'rinishining versiya belgisi. Quyidagi misolda client nusxani 27 soniya yangi deb oladi. Keyin mavjud belgini `If-None-Match` bilan yuboradi. Versiya o'zgarmagan bo'lsa, server `304` qaytaradi va client mavjud body'ni ishlatadi. Versiya o'zgarganda yangi body va ETag bilan `200` keladi.

**EN** The first response carries a freshness lifetime and a validator. After expiry the client can conditionally revalidate. A 304 avoids retransmitting the representation body, but still costs a round trip. Use a cache key that distinguishes different representations and control whether personalized responses may be stored by shared caches.

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=27
ETag: "branch-27-v3"

{"branch":27,"name":"Central"}
```

```http
GET /branches/27 HTTP/1.1
Host: example.test
If-None-Match: "branch-27-v3"
```

### Kechikkan yozuv / Deferred writes and convergence

**UZ** *Write-through* usulida yozish yo'li asosiy saqlash joyi bilan cache'ni muvofiqlashtiradi. *Write-behind* o'zgarishni keyinroq asosiy joyga yetkazadi. Bu javobni tezlatishi mumkin, lekin navbat yo'qolsa tasdiqlangan yozuv ham yo'qolishi ehtimoli bor. *Eventual consistency* - yangi o'zgarishlar to'xtasa va yetkazish davom etsa, nusxalar oxirida bir holatga kelishi. Bu atama aniq kechikish chegarasini bermaydi.

**EN** With cache-aside, a concurrent reader can refill an old value just after a writer invalidates the key. A version check at refill time or a short TTL can reduce the impact. Write-behind requires a durable handoff if an acknowledgement promises persistence. It is one source of delayed visibility. Asynchronous replication can also produce eventual consistency.

**UZ** Bitta eski qiymat qaytib kelishining yana bir yo'li bor. O'quvchi cache'da qiymat topolmay bazadan eski nusxani oldi. Shu orada boshqa so'rov bazani yangilab, cache'ni tozaladi. Birinchi so'rov endi eski qiymatni cache'ga qayta yozishi mumkin. Versiyani tekshirib yozish yoki qisqa TTL eskirish ta'sirini kamaytiradi.

**UZ** **Mashq.** Haydovchi rasmi bir daqiqa eski ko'rinsa mayli, lekin to'lov ikki marta olinmasligi kerak. Rasm uchun versiyalangan URL va CDN tanlang. To'lov uchun yagona request key va transaction ishlating. Cache'dagi to'lov holatini faqat ko'rsatish uchun o'qing.

**EN** **Checkpoint.** For a profile picture and a charge, state what a stale read could cost. A versioned image can be cached for reuse. Charge creation needs a unique operation key and a durable transaction even when a cached status page lags.

[HTTP caching, RFC 9111](https://www.rfc-editor.org/rfc/rfc9111) · [AWS caching strategies](https://aws.amazon.com/builders-library/caching-challenges-and-strategies/) · [Scaling Memcache at Facebook](https://www.usenix.org/conference/nsdi13/technical-sessions/presentation/nishtala)

<a id="events"></a>

## 5. Hodisa va xabar yetkazish / Events and messaging

### Buyruqdan hodisagacha / From command to event

**UZ** `BookRide` - bajarilishi so'ralgan buyruq (*command*). U rad etilishi mumkin. `RideBooked` - sodir bo'lgan fakt (*event*). Safarni saqlab bo'lgach notification va analytics alohida ishlashi mumkin. Agar servis avval database'ga yozib, keyin broker'ga yuborishdan oldin o'chsa, safar bor, xabar esa yo'q. *Transactional outbox* safar va yuboriladigan event'ni bitta transaction'da saqlaydi.

**EN** A command asks for a change. An event records a fact. The outbox protects the handoff from the database to a message broker: commit the ride and its pending event together. A relay publishes pending rows and records progress. If it crashes after publishing but before recording success, the event may be sent again.

![Outbox, broker, independent queues and consumers](images/events.png)

### Queue, acknowledgement va qayta urinish / Delivery and recovery

**UZ** *Queue* ishni consumer bo'shaguncha ushlab turadi. Bitta queue'ni tinglayotgan ikki worker odatda ishni bo'lishadi. Worker natijani saqlagach *acknowledgement* (ack), ya'ni qabul qilib ishlov berganini tasdiqlaydi. Natija yozilib, ack yo'qolsa, o'sha xabar yana kelishi mumkin. `event_id` va consumer nomini yagona juft kalit qilib, natija bilan bir transaction'da saqlang.

**EN** For at-least-once processing, assume duplicates. A unique `(consumer, event_id)` alongside the database effect lets a retry skip work already committed. An external effect such as sending a notification needs its own idempotency key or delivery record and a recovery policy. Publisher confirms and consumer acknowledgements cover different links of the chain.

### Pub/sub va fan-out / Independent subscriptions

**UZ** *Pub/sub* bitta nashrni bir nechta mustaqil obunaga tarqatadi. *Fan-out* shu tarqalish jarayoni. Notification va analytics har biri o'z queue'sida nusxa oladi. Analytics sekinlashsa, xabar yuboruvchi worker uning ortida kutmasligi kerak. Queue chuqurligini va eng eski xabar yoshini ikkala obunada alohida kuzating.

**EN** A work queue spreads tasks among competing workers. Pub/sub gives each intended subscription its own stream of work. For ride events, route by ride ID when per-ride ordering matters and include a version to detect late updates. Cap retries with backoff and route persistently failing messages to a dead-letter queue for inspection and controlled replay.

**UZ** **Mashq.** Sekundiga 270 event keladi. Bitta worker sekundiga 90 tasini tugatadi. Ikkita worker bilan navbat har soniyada 90 taga o'sadi. To'rtinchi worker ham ishga tushib, jami tezlik 360 ga yetsa, kelish tezligi o'zgarmagan sharoitda 2700 ta yig'ilgan event 30 soniyada tugaydi.

**EN** **Checkpoint.** With two workers the backlog grows at `270 - 180 = 90/s`. Four workers give a net drain of `360 - 270 = 90/s`, so 2,700 queued records take 30 seconds to clear. This assumes equal processing costs and enough downstream capacity.

[AWS transactional outbox](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html) · [RabbitMQ work queues](https://www.rabbitmq.com/tutorials/tutorial-two-python) · [Publish/subscribe](https://www.rabbitmq.com/tutorials/tutorial-three-python) · [Acknowledgements](https://www.rabbitmq.com/docs/confirms)

<a id="design"></a>

## 6. Dizayn suhbati va uch loyiha / Interview and three worked designs

### Talab va hisob / Requirements and estimates

**UZ** Suhbat boshida foydalanuvchi qilishi kerak bo'lgan ishni ayting. "Yo'lovchi haydovchi chaqiradi" - *functional requirement*, ya'ni xizmat bajaradigan vazifa. "So'rovlarning 99 foiziga 300 ms ichida javob beramiz" - o'lchanadigan sifat talabi. Shu maqsadning kuzatiladigan o'lchovi *SLI*, tanlangan chegarasi *SLO* deyiladi. O'lchovni qayerda va qaysi vaqt oralig'ida olishingizni kelishib oling.

**EN** Agree on actors, operations, invariants and what is out of scope. Set an observable target, such as 99% of valid booking requests receiving a decision within 300 ms over a rolling 28 days. Specify whether refusals are correct outcomes. Averages alone hide slow users. Estimate peak request rate, bytes and retention independently.

| Bosqich / Stage | Suhbatda yoziladigan natija / Artifact |
|---|---|
| 0-5 min | Asosiy foydalanish holati va buzilmas qoida / One user journey and an invariant |
| 5-10 min | Peak yuklama, birliklar, taxminlar / Peak load with units and assumptions |
| 10-20 min | API, saqlanadigan yozuv va so'rov yo'li / API, records and request path |
| 20-30 min | Eng band kalit yoki uzilish, tiklanish yo'li / Hottest key or failure and recovery |
| 30-35 min | Muqobil dizayn va qachon unga o'tish / Alternative and a measurable trigger |

[Google SRE on defining SLOs](https://sre.google/workbook/implementing-slos/)

### A. Twitter turidagi feed / A Twitter-style feed

**UZ** Vazifa - post yozish va kuzatilgan mualliflarning so'nggi postlarini sahifalab o'qish. `POST /posts` postni saqlaydi. `GET /feed?cursor=...` keyingi sahifani oladi. Barqaror cursor uchun oxirgi postning vaqti va ID'sini birga saqlang. `posts` mualliflik tarixi, `follows` obunalar, `inbox(user_id, post_id)` esa oldindan tayyorlangan feed. Inbox qayta yaratilishi mumkin.

**UZ** *Fan-out on write* post yozilganda har bir kuzatuvchining inbox'iga yozuv qo'shadi. Feed'ni ochish tezlashadi, post tarqatishdagi ish ko'payadi. *Fan-out on read* esa kuzatilgan mualliflarning postlarini o'qish vaqtida yig'adi.

**EN** With fan-out on write, a new post enqueues deliveries to followers' inboxes. Timeline reads are then relatively cheap. With fan-out on read, fetch recent posts for followed authors and merge at request time. Reads cost more, but publishing no longer depends on follower count. Use the unique pair `(user_id, post_id)` to deduplicate an inbox retry.

**UZ** **Mashhurlik muammosi.** Muallifning 2,7 million kuzatuvchisi bor. Worker'lar uning postiga sekundiga jami 27 000 ta inbox yozuvi ajratsa, hammaga tarqatishning quyi chegarasi 100 soniya. Feed 2 soniyada yangilanishi talab qilinsa, shu muallif uchun postni o'qish paytida qo'shib ko'ring. Oddiy mualliflar uchun tayyor inbox qoladi. O'chirilgan post yoki yopiq profil uchun o'qish vaqtida ruxsatni qayta tekshiring.

**EN** At an allocated rate of 27,000 inbox entries/s, delivering to 2.7 million followers takes at least 100 seconds before retries and competing posts. A hybrid design merges high-fan-out authors at read time. Switch based on fan-out completion lag and read latency. In a partial outage, serve an older timeline with a cursor, and let workers catch up. Visibility checks still apply to previously materialized entries.

### B. WhatsApp turidagi chat / A WhatsApp-style chat

**UZ** Bu mashqda 1 million ochiq ulanish bor. Client doimiy *WebSocket* ulanishini gateway'da saqlaydi. Jo'natuvchi `client_message_id` beradi. Server xabarni suhbat tarixiga saqlab, keyin qabul qilganini tasdiqlaydi. Qabul qiluvchining gateway'i xabarni uning telefoniga yetkazadi. "Server saqladi", "qurilmaga yetdi" va "o'qildi" uch xil holat.

**UZ** Telefon qayta ulanganda oxirgi uzluksiz olingan xabar raqamini bildiradi. Server suhbat tarixidan yetishmagan xabarlarni yuboradi. Bir xil ID takror kelsa, telefon uni bitta xabar qilib ko'rsatadi. Shu yo'l bilan gateway qayta ishga tushganda ham tarix tiklanadi.

**EN** Track routes from devices to gateways. Store each message once per sender request ID, assign a conversation sequence, and push to connected recipients. A client reconnects with its last contiguous sequence, fetches missing messages and deduplicates by message ID. One user may have several devices. Keep the durable message log independent of ephemeral socket routes.

**UZ** Bir gateway yuklama sinovida maqsadli kechikishda 25 000 ta ulanishni ko'tardi, deb olaylik. 1 million ulanishga 40 ta gateway kerak. Har birini sinovdagi sig'imning 80 foizida ishlatsak, 50 ta kerak. Shunda bittasi o'chgandan keyin ham qolganlar 80 foizdan oshmasin desak, 51 ta ajratamiz. Sekundiga yuboriladigan xabarlar sonini alohida hisoblang.

**EN** A million mostly idle sockets and a million active senders have different costs. Measure per-connection memory, message rate, TLS overhead and bandwidth. If 1% of the connected clients each send one message per second, that is 10,000 inbound messages/s before group fan-out. A gateway failure can cause a reconnect wave. Clients should reconnect with backoff and jitter. The sizing and protocol choices here are exercise assumptions.

[WebSocket protocol](https://www.rfc-editor.org/rfc/rfc6455) · [Google SRE on overloaded systems](https://sre.google/sre-book/handling-overload/)

### C. Uber turidagi qidiruv / Uber-style driver matching

![Location updates, candidate lookup and atomic assignment](images/matching.png)

**UZ** Haydovchi har 5 soniyada GPS koordinatasi va vaqtini yuboradi. 27 000 faol haydovchi sekundiga o'rtacha 5400 ta yangilanish beradi. Eski signal kechiksa, yangi joylashuv ustidan yozmasligi kerak. Har bir haydovchi uchun kuzatuv vaqti yoki versiyasini solishtiring. So'nggi signal belgilangan yoshdan o'tsa, haydovchini nomzodlar ro'yxatidan chiqaring.

**EN** Index the most recent location by spatial cell and driver ID. Uber published H3, a hierarchical grid that can group nearby locations. Our exercise uses H3 to collect candidates in the pickup cell and adjacent cells. Tune resolution to local density. At a cell boundary a driver just across the line may be closer than one in the same cell.

**UZ** Yo'lovchi so'rov yuborganda uning katagi va qo'shni kataklarni tekshiring. Kam nomzod topilsa, doirani xarajat va vaqt chegarasigacha kengaytiring. Nomzodlarni masofa bo'yicha qisqartiring, so'ng yo'ldagi yetib kelish vaqti (*ETA*) bilan tartiblang. Daryo yoki bir tomonlama ko'cha sabab xaritada yaqin mashina yo'lda uzoq bo'lishi mumkin. Tanlangan haydovchini 3-bobdagi atomar yozuv bilan band qiling.

**EN** A grid is a candidate filter. Compare estimated travel time for the shortlist, then atomically claim one available driver. A conflict means trying the next candidate within the rider's deadline. Expire unanswered offers. Track time to a successful match, stale-candidate rate and conflicts per attempt. These endpoints and thresholds illustrate one possible dispatch service.

[Uber Engineering on H3](https://www.uber.com/blog/h3/) · [H3 grid traversal](https://h3geo.org/docs/api/traversal/)

### Yakuniy mashq / Design review

**UZ** Filial 27 tig'iz vaqtda uzilib qoldi. Xaritada haydovchi hali ko'rinadi, booking so'roviga timeout keldi, analytics ikki nusxa event oldi. Har bir belgi uchun haqiqat qayerda saqlanishini, qanday tiklanishni va nimani o'lchashni yozing. Javobingizni jadval bilan solishtiring.

**EN** A busy branch loses connectivity. A driver remains visible, a booking times out, and analytics receives two copies of an event. Identify the authoritative record, recovery action and metric for each symptom.

| Belgi / Symptom | Tiklanish / Recovery | O'lchov / Metric |
|---|---|---|
| Eski xarita nuqtasi / Old map marker | Oxirgi signal yoshini tekshiring, nomzodni chiqarib turing. / Exclude a candidate whose last signal is too old. | Location age at match |
| Natijasi noma'lum booking / Timed-out booking | Bitta request key bilan saqlangan qarorni o'qing yoki yana so'rang. / Recover or retry the recorded decision with the same request key. | Unknown-outcome rate |
| Takrorlangan event / Duplicate event | Consumer va event ID bo'yicha avvalgi ishlovni tekshiring. / Consult the consumer's durable deduplication record. | Duplicate deliveries vs. duplicate effects |

**UZ** Mustaqil o'qish tartibi: avval OSTEP'dan process va xotira bo'limlarini, keyin Google SRE'dan overload bobini o'qing. Oxirida Memcache maqolasidan eng band kalit haqidagi fikrni feed misoliga qo'llang. Har bir tanlovga uni o'zgartirishga majbur qiladigan bitta o'lchov yozing.

**EN** For a second pass, read the OSTEP chapters on processes and memory, review overload in Google SRE, and apply the Memcache paper's discussion of concentrated read traffic to the feed exercise. For each design choice, write down one measured observation that would make you change it.

[OSTEP](https://pages.cs.wisc.edu/~remzi/OSTEP/) · [Google SRE](https://sre.google/sre-book/handling-overload/) · [USENIX Memcache paper](https://www.usenix.org/conference/nsdi13/technical-sessions/presentation/nishtala)
