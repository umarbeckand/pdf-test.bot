import pdfplumber

def extract_text(file_path: str) -> str:
    try:
        text = ""

        with pdfplumber.open(file_path) as pdf:
            for page in pdf.pages:
                page_text = page.extract_text()
                if page_text:
                    text += page_text + "\n"

        return clean_text(text)

    except Exception as e:
        raise ValueError(f"Ошибка обработки PDF: {str(e)}")


def clean_text(text: str) -> str:
    text = text.replace("\n", " ")
    text = " ".join(text.split())
    return text