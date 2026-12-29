# Локальная проверка

Из корня в POSIX shell или Git Bash

```sh
python scripts/test_install.py
cd scripts
go test video.go video_test.go
go test spotify-filter.go spotify-filter_test.go
for f in *.sh S98alicespotify; do sh -n "$f" || exit 1; done
sh test-health.sh
sh test-handoff.sh
```

Тесты используют синтетические данные. Не сохраняйте реальные голосовые команды, идентификаторы устройств и ответы API. Изменения запуска, звука или маршрутизации требуют проверки на отдельной тестовой колонке перед стабильным выпуском.
