class DocuMindError(Exception):
    """Base exception for DocuMind."""


class CollectionNotFoundError(DocuMindError):
    def __init__(self, collection_id: str) -> None:
        self.collection_id = collection_id
        super().__init__(f"Collection '{collection_id}' not found")


class DocumentNotFoundError(DocuMindError):
    def __init__(self, document_id: str) -> None:
        self.document_id = document_id
        super().__init__(f"Document '{document_id}' not found")


class DocumentTooLargeError(DocuMindError):
    def __init__(self, page_count: int, max_pages: int) -> None:
        self.page_count = page_count
        self.max_pages = max_pages
        super().__init__(f"Document has {page_count} pages, max is {max_pages}")


class UnsupportedFileTypeError(DocuMindError):
    def __init__(self, content_type: str) -> None:
        self.content_type = content_type
        super().__init__(f"Unsupported file type: {content_type}")


class DocumentProcessingError(DocuMindError):
    def __init__(self, document_id: str, reason: str) -> None:
        self.document_id = document_id
        self.reason = reason
        super().__init__(f"Processing failed for document '{document_id}': {reason}")


class InvalidApiKeyError(DocuMindError):
    def __init__(self) -> None:
        super().__init__("Invalid or missing API key")


class RateLimitExceededError(DocuMindError):
    def __init__(self, retry_after: int) -> None:
        self.retry_after = retry_after
        super().__init__(f"Rate limit exceeded. Retry after {retry_after}s")


class LLMProviderError(DocuMindError):
    def __init__(self, provider: str, reason: str) -> None:
        self.provider = provider
        self.reason = reason
        super().__init__(f"LLM provider '{provider}' error: {reason}")


class InsufficientContextError(DocuMindError):
    def __init__(self) -> None:
        super().__init__("No relevant context found to answer the question")
