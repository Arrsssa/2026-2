import re

from langchain_core.tools import tool

from .schemas import Locale


# All entries describe a fictional campus used for the local demo.
FAQ = (
    (
        r'прототип|жетон|prototype|token|시제품|토큰|시연용',
        {
            'ko': '시제품 시연용 토큰은 매주 수요일 16:40~17:10에 C-17 창구에서 받을 수 있습니다.',
            'ru': 'Жетоны для демонстрации прототипов выдают в окне C-17 по средам с 16:40 до 17:10.',
        },
    ),
    (
        r'час|открыт|hours|open|운영|시간',
        {'ko': '실습 스튜디오는 평일 10:00~18:00에 운영합니다.',
         'ru': 'Учебная студия открыта по будням с 10:00 до 18:00.'},
    ),
    (
        r'запис|брон|book|reserv|예약',
        {'ko': '체험 방문은 방문 예정일 기준 1영업일 전까지 실습 스튜디오에 예약해 주세요.',
         'ru': 'Пробное посещение бронируют в учебной студии за один рабочий день.'},
    ),
)

PRODUCT_FAQ = (
    (r'가격|얼마(?!나)|price|стоим|стоит|цен',
     {'ko': '가상 상품 Study Light 탁상형 LED 램프의 가격은 ₩29 000입니다.',
      'ru': 'Вымышленная настольная LED-лампа Study Light стоит ₩29 000.'}),
    (r'케이블|구성품|들어 있|포함|адаптер|кабель|комплект|входит',
     {'ko': 'Study Light에는 USB-C 케이블이 포함되며 전원 어댑터는 포함되지 않습니다.',
      'ru': 'В комплект Study Light входит кабель USB-C, адаптер питания не входит.'}),
    (r'밝기|모드|яркост|режим',
     {'ko': 'Study Light는 밝기 모드가 3가지입니다.',
      'ru': 'У Study Light три режима яркости.'}),
    (r'전원|전압|5\s*[vв]|питани|напряжен',
     {'ko': 'Study Light는 USB-C 5 V 전원으로 작동합니다.',
      'ru': 'Питание Study Light — USB-C 5 В.'}),
    (r'배송|배달|достав',
     {'ko': 'Study Light는 한국 내 배송에 2~3영업일이 걸립니다.',
      'ru': 'Доставка Study Light по Корее занимает 2–3 рабочих дня.'}),
    (r'반품|환불|возврат|вернуть',
     {'ko': '사용하지 않은 Study Light는 수령 후 7일 이내에 반품할 수 있습니다.',
      'ru': 'Неиспользованную Study Light можно вернуть в течение 7 дней после получения.'}),
)

MISSING = {
    'ko': '이 문의에 관한 확인된 정보가 없습니다. 담당자에게 확인이 필요합니다.',
    'ru': 'Подтверждённой информации по этой части вопроса нет. Требуется уточнение у ответственного.',
}


def faq_answer(query: str, language: Locale) -> str:
    product = [answers[language] for pattern, answers in PRODUCT_FAQ
               if re.search(pattern, query, flags=re.IGNORECASE)]
    if product or re.search(r'할인|discount|скидк|study light|램프|ламп', query, re.IGNORECASE):
        if re.search(r'할인|discount|скидк', query, re.IGNORECASE):
            product.append(MISSING[language])
        return '\n'.join(product) if product else MISSING[language]
    missing = {
        'ko': 'FAQ에서 이 질문에 대한 확인된 정보를 찾지 못했습니다.',
        'ru': 'В FAQ нет подтверждённых сведений по этому вопросу.',
    }
    return next(
        (answers[language] for pattern, answers in FAQ if re.search(pattern, query, flags=re.IGNORECASE)),
        missing[language],
    )


@tool
def lookup_faq(query: str) -> str:
    """가상 Study Light 상품과 실습 스튜디오의 FAQ를 검색합니다. 댓글의 질문 전체를 같은 언어로 입력하세요."""
    language = 'ru' if re.search(r'[а-яё]', query, re.IGNORECASE) else 'ko'
    return faq_answer(query, language)
