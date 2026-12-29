# Зависимости и границы распространения

| Компонент | Назначение | Условия |
|---|---|---|
| [Horohi / Soloist Station Lite](https://github.com/Horohi/soloist-station-lite) | Мост и пакет Plum 1.6.3 | Автор указывает MIT для моста, скриптов и тестов. Движок Soloist принадлежит Spotify AB и проприетарный. |
| [ytm-alice 0.7.8](https://github.com/SPAWNRYS-ban/ytm-alice/releases/tag/v0.7.8) | Резервный клиент | См. [уведомления проекта](https://github.com/SPAWNRYS-ban/ytm-alice/tree/main/licenses). Общего разрешения на перепубликацию пакета не предполагаем. |
| [Hysteria 2.14.1](https://github.com/apernet/hysteria/releases/tag/app%2Fv2.14.1) | VPN-клиент | Используется локально. См. условия upstream и его зависимостей. |
| [ALSA 1.2.12](https://github.com/alsa-project/alsa-lib/blob/v1.2.12/include/pcm_ioplug.h) | Интерфейс плагина PCM | Заголовок с указанием LGPL. Получается при сборке, не включён в архив исходников. |

Версии, SHA-256 и ревизия моста закреплены в [build.py](../scripts/build.py). Патчи применяются к локальной копии. Сборка создаёт производные файлы в .local. Они не входят в лицензию этого проекта. Перед любым распространением бинарников потребуется отдельная проверка прав. Условия сервисов и доступность API могут измениться.
