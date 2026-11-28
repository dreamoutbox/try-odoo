from enum import Enum


class AllowedExtension(str, Enum):
    """Permitted file extensions for single-file uploads."""

    PDF = ".pdf"
    PNG = ".png"
    JPG = ".jpg"
    JPEG = ".jpeg"
    TXT = ".txt"
    CSV = ".csv"
    DOCX = ".docx"
    XLSX = ".xlsx"

    @classmethod
    def values(cls) -> set[str]:
        """Return all allowed lowercase extensions including the leading dot.

        Returns:
            set[str]: Set of allowed extensions (for example, {'.pdf', '.png', ...}).

        Example:
            if ext not in AllowedExtension.values():
                raise ValidationError("Unsupported file type")
        """
        return {member.value for member in cls}
