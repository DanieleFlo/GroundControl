"""Wiki guides: pages composed from chapters that agents write."""

from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

Line = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[^\r\n]*$")]
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, pattern=r"^[^\r\n]*$")]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class Chapter(BaseModel):
    """One titled text. `about` holds the revision of each specification when it was written."""

    id: str
    title: Title
    subtitle: Line = ""
    body: Text
    about: dict[str, int] = Field(default_factory=dict)


class Guide(BaseModel):
    """An ordered list of chapters published as one page."""

    id: str
    title: Title
    summary: Line = ""
    chapters: list[Chapter] = Field(default_factory=list)
