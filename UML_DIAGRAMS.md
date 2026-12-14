# UML Diagrams

## 1. UML Class Diagram (Modules & Interfaces)

```mermaid
classDiagram
    direction TB

    class ISkillExtractor {
        <<interface>>
        +extract(text: str) list~str~
    }
    class IResumeReader {
        <<interface>>
        +extract_text(file_path: Path) str
    }
    class IJobReader {
        <<interface>>
        +load_snapshot() JobSnapshot
    }
    class IJobRepository {
        <<interface>>
        +existing_job_ids(source: str) list~str~
        +save_source(source: str, jobs: list, received: int, statuses: dict) int
    }
    class IJobSource {
        <<interface>>
        +source_name: str
        +allowed_hosts: set~str~
        +fetch_raw_jobs() list~dict~
        +prepare_job(raw: dict) tuple
        +fetch_statuses(existing_ids, prepared_jobs) dict
    }

    class SkillExtractor {
        -_nlp: Language
        -_matcher: PhraseMatcher
        -_canonical_by_match_id: dict~int, str~
        +extract(text: str) list~str~
    }
    class PdfResumeReader {
        +max_bytes: int
        +max_pages: int
        +extract_text(file_path: Path) str
    }
    class MySQLJobReader {
        -_connect() Connection
        +load_snapshot() JobSnapshot
    }
    class MySQLJobRepository {
        -_connect() Connection
        +existing_job_ids(source: str) list~str~
        +save_source(source, jobs, received, statuses) int
    }

    class JobNormalizer {
        <<abstract>>
        +source_name: str
        +allowed_hosts: set~str~
        +normalize(raw: dict) tuple
        #_extract_fields(raw: dict) tuple
    }
    class RemotiveNormalizer {
        +source_name: str
        +allowed_hosts: set~str~
        #_extract_fields(raw: dict) tuple
    }
    class JobicyNormalizer {
        +source_name: str
        +allowed_hosts: set~str~
        #_extract_fields(raw: dict) tuple
    }

    class RemotiveSource {
        +API_URL: str
        -_normalizer: RemotiveNormalizer
        +fetch_raw_jobs() list~dict~
        +prepare_job(raw: dict) tuple
    }
    class JobicySource {
        -_normalizer: JobicyNormalizer
        +fetch_raw_jobs() list~dict~
        +prepare_job(raw: dict) tuple
        +fetch_statuses(existing_ids, prepared_jobs) dict
    }

    class Job {
        +source: str
        +source_job_id: str
        +title: str
        +company_name: str
        +location: str
        +url: str
        +skills: frozenset~str~
    }
    class JobMatch {
        +job: Job
        +matched_skills: tuple~str~
        +missing_skills: tuple~str~
        +coverage() Fraction
        +percentage() float
    }

    class MatchingService {
        +skill_extractor: ISkillExtractor
        +job_reader: IJobReader
        +resume_reader: IResumeReader
        +search(resume_path: Path, limit: int) SearchResult
    }
    class JobSyncService {
        +sources: list~IJobSource~
        +repository: IJobRepository
        +skill_extractor: ISkillExtractor
        +prepare_all(source: IJobSource, raw_jobs: list) list
        +sync_source(source: IJobSource) int
        +sync_all() bool
    }
    class ResumeMatcherApp {
        +root: Window
        +matching_service: MatchingService
        +selected_pdf: Path
        +select_pdf() void
        +start_search(pdf_path: Path) void
        +show_results(result: SearchResult) void
        +open_selected_listing() void
    }

    ISkillExtractor <|.. SkillExtractor
    IResumeReader <|.. PdfResumeReader
    IJobReader <|.. MySQLJobReader
    IJobRepository <|.. MySQLJobRepository
    IJobSource <|.. RemotiveSource
    IJobSource <|.. JobicySource
    JobNormalizer <|-- RemotiveNormalizer
    JobNormalizer <|-- JobicyNormalizer

    RemotiveSource --> "1" RemotiveNormalizer : uses
    JobicySource --> "1" JobicyNormalizer : uses

    ResumeMatcherApp --> "1" MatchingService : invokes
    MatchingService --> "1" ISkillExtractor : depends on
    MatchingService --> "1" IJobReader : depends on
    MatchingService --> "1" IResumeReader : depends on
    MatchingService ..> JobMatch : ranks

    JobSyncService --> "1..*" IJobSource : orchestrates
    JobSyncService --> "1" IJobRepository : persists via
    JobSyncService --> "1" ISkillExtractor : extracts skills

    MySQLJobReader ..> Job : loads
    JobMatch "many" --> "1" Job : references

```

## 2. UML Sequence Diagram (Modules & Interfaces)

```mermaid
sequenceDiagram
    participant App as ResumeMatcherApp
    participant MS as MatchingService
    participant RR as IResumeReader (PdfResumeReader)
    participant SE as ISkillExtractor (SkillExtractor)
    participant JR as IJobReader (MySQLJobReader)
    participant CMP as comparison (JobMatch / rank_jobs)

    App->>App: start_search(pdf_path)
    App->>+MS: search(pdf_path, limit=5)

    MS->>+RR: extract_text(pdf_path)
    alt Invalid, encrypted, or empty PDF
        RR-->>MS: raise ResumeProcessingError
        MS-->>App: error payload
        App->>App: show_error(message)
    else Valid text-based PDF
        RR-->>-MS: resume_text
        MS->>+SE: extract(resume_text)
        SE->>SE: _normalize() & PhraseMatcher
        SE-->>-MS: resume_skills

        MS->>+JR: load_snapshot()
        JR-->>-MS: JobSnapshot(jobs, refresh_times)

        MS->>+CMP: rank_jobs(resume_skills, jobs, limit=5)
        CMP->>CMP: compare_skills()
        CMP-->>-MS: top JobMatch list

        MS-->>-App: SearchResult
        App->>App: show_results(result)
    end

```