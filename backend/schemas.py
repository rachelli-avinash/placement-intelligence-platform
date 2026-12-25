from datetime import date, datetime
from pydantic import BaseModel, EmailStr, Field, ConfigDict


class RegisterIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=200)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    college_id: int


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    full_name: str
    email: EmailStr
    role: str
    college_id: int


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class CollegeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
class ProfileIn(BaseModel):
    roll_no: str | None = Field(default=None, max_length=30)
    branch: str | None = Field(default=None, max_length=50)
    batch_year: int | None = Field(default=None, ge=2000, le=2100)
    cgpa: float | None = Field(default=None, ge=0, le=10)
    backlogs: int = Field(default=0, ge=0, le=50)
    phone: str | None = Field(default=None, max_length=20)
    github_username: str | None = Field(default=None, max_length=100)
    leetcode_username: str | None = Field(default=None, max_length=100)
    bio: str | None = Field(default=None, max_length=1000)


class ProfileOut(ProfileIn):
    model_config = ConfigDict(from_attributes=True)


class ProjectIn(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    repo_url: str | None = Field(default=None, max_length=300, pattern=r"^https?://")
    tech_stack: str | None = Field(default=None, max_length=300)


class ProjectOut(ProjectIn):
    model_config = ConfigDict(from_attributes=True)
    id: int


class CertificateIn(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    issuer: str | None = Field(default=None, max_length=200)
    issue_date: date | None = None
    credential_url: str | None = Field(default=None, max_length=300, pattern=r"^https?://")


class CertificateOut(CertificateIn):
    model_config = ConfigDict(from_attributes=True)
    id: int


class SkillIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)


class SkillOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    state: str


class ProfileFull(ProfileOut):
    projects: list[ProjectOut] = []
    certificates: list[CertificateOut] = []
    skills: list[SkillOut] = [] 

class EvidenceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    source: str
    kind: str
    title: str
    url: str | None = None
    data: dict


class GithubStatus(BaseModel):
    connected: bool
    github_login: str | None = None
    connected_at: datetime | None = None
    last_synced_at: datetime | None = None
    repo_count: int = 0   
class SkillEvidenceOut(BaseModel):
    title: str
    url: str | None = None
    code_bytes: int = 0
    keyword_match: bool = False


class SkillDetail(BaseModel):
    id: int
    name: str
    state: str
    source: str
    confidence: float
    reason: str | None = None
    proof_date: datetime | None = None
    expires_at: datetime | None = None
    evidence: list[SkillEvidenceOut] = []
    attested_by: str | None = None


class AttestIn(BaseModel):
    note: str = Field(min_length=5, max_length=500)


class StudentSummary(BaseModel):
    id: int
    full_name: str
    email: EmailStr
    verified: int = 0
    evidence_linked: int = 0
    observed: int = 0
    claimed: int = 0
    expired: int = 0