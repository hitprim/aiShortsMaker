from enum import Enum


class HookFormula(str, Enum):
    """Тип хука - то, что оптимизирует петля обучения (§3, §5).

    Значение каждой формулы используется и в промпте генерации, и как ключ
    для агрегации retention в PerformanceRecord. Расширяется по мере того,
    как находим работающие паттерны.
    """

    OPEN_LOOP = "open_loop"
    CONFLICT = "conflict"
    FORBIDDEN_KNOWLEDGE = "forbidden_knowledge"
    NUMBER_LIST = "number_list"
    CONFESSION = "confession"
