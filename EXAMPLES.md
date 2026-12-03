# Приклади

## Шаблон нотифікації: іконка, заголовок, текст

**Settings → Devices & services → AWTRIX NG Notify → Configure**, поле
"Default notification settings":

```yaml
sound:
  file: 0028_beep-beep
repeat: 2
layout:
  version: 1
  regions:
    - id: icon
      box:
        - 0
        - 0
        - 8
        - 8
      icon: '46505'
    - id: title
      box:
        - 0
        - 0
        - 52
        - 8
      text: '{{ title | default(''HA'', true) }}'
      color: '#FF0000'
    - id: body
      box:
        - 0
        - 8
        - 52
        - 8
      text: '{{ message }}'
      textCase: asTyped
```

Виклик:

```yaml
action: notify.send_message
target:
  entity_id: <notify-сутність годинника>
data:
  title: Двері
  message: Хтось прийшов
```

- Без `title` показується `HA`.
- Шаблон діє тільки для `notify.send_message` і спільний для всіх годинників.
- `layout` не поєднується з `textColor` та іншими візуальними ключами верхнього рівня:
  годинник відхилить нотифікацію.
