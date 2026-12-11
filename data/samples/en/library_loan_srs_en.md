# Software Requirements Specification: Saesol City Library Mobile Loan Service

| Item | Value |
|---|---|
| Document version | 1.0 |
| Date | 2026-12-12 |
| Status | Draft for review |

> This is a **fictional requirements specification** written for a portfolio demo. It is an English version of `data/samples/ko/library_loan_srs.md` with the same requirement IDs and values. The organization and systems in it are not real.

## 1. Introduction

### 1.1 Purpose
This document defines the functional and non-functional requirements of the Saesol City Library mobile loan service (the "system"). Its purpose is to give the development team, the QA team and the library operations team a shared understanding of the requirements and a basis for verification.

### 1.2 Scope
The system lets library members use a smartphone app to search for books, reserve books, extend loans and receive return reminders. It integrates with the self-service checkout machines in the library, but hardware control of those machines is out of scope.

### 1.3 Definitions
| Term | Definition |
|---|---|
| Member | A user who has joined the library and has a member number |
| Loan | A book that a member has borrowed |
| Reservation | A request to borrow a book that is on loan, first in line after it is returned |
| Overdue | A loan that has passed its due date without being returned |
| Loan suspension | A period in which a member cannot borrow new books because of an overdue loan |

### 1.4 References
- IEEE Std 830-1998, Recommended Practice for Software Requirements Specifications
- Saesol City Library usage rules (fictional document)

### 1.5 Overview
Section 2 gives an overall description of the system, and section 3 lists detailed, verifiable requirements.

## 2. Overall Description

### 2.1 Product Perspective
The system consists of a mobile app that uses the API of the existing library management system (LMS) and a notification server.

### 2.2 Product Functions
- Member login
- Book search and book details
- Loan status and loan extension
- Reservation of books on loan
- Due date and overdue notifications

### 2.3 User Characteristics
- Members: aged 7 and older, with varied experience using smartphones
- Librarians: check reservations and overdue loans in the admin web page

### 2.4 Constraints
- Member data is stored only in the LMS and not on the device.
- The app supports Android 12 or later and iOS 16 or later.

### 2.5 Assumptions and Dependencies
- The LMS API is assumed to be available at least 99.5% of the time during opening hours.

## 3. Specific Requirements

### 3.1 Functional Requirements

#### FR-01 Member login
- Description: Members shall be able to log in with their member number and password. After 5 consecutive wrong passwords, the account is locked for 30 minutes.
- Priority: High

#### FR-02 Book search
- Description: Members shall be able to search for books by title, author or ISBN. The search term must be between 2 and 50 characters, and results are shown 20 per page.
- Priority: High

#### FR-03 Book details
- Description: When a book is selected in the search results, the system shall show its title, author, publisher, shelf location, availability and number of reservations.
- Priority: Medium

#### FR-04 Loan status
- Description: Members shall be able to see the list of books they currently have on loan and the due date of each book. Overdue books are shown at the top of the list in red.
- Priority: High

#### FR-05 Loan extension
- Description: Members shall be able to extend a loan once, by 7 days, before its due date. A loan cannot be extended if the book has a reservation or the member has an overdue loan, and the system shall tell the member why the extension was refused.
- Priority: High

#### FR-06 Book reservation
- Description: Members shall be able to reserve a book that is on loan. A member can hold at most 3 reservations at the same time and cannot reserve the same book twice. Books that are available for loan cannot be reserved.
- Priority: Medium

#### FR-07 Reservation cancellation
- Description: Members shall be able to cancel their own reservation at any time. When a reservation is cancelled, everyone after it in the queue moves up one place.
- Priority: Low

#### FR-08 Due date reminder
- Description: The system shall send a push notification at 9:00 AM 3 days and 1 day before the due date. It does not send the notification if the member has turned notifications off.
- Priority: Medium

#### FR-09 Reserved book arrival notice
- Description: When a reserved book is returned and becomes available, the system shall notify the member immediately. If the member does not borrow it within 3 days, the reservation is cancelled automatically and passes to the next member in the queue.
- Priority: Medium

#### FR-10 Loan suspension notice
- Description: When a member whose loans are suspended because of an overdue book logs in, the system shall show the date the suspension ends. The suspension lasts as many days as the loan was overdue.
- Priority: Medium

### 3.2 Non-functional Requirements

#### NFR-01 Response time
- Description: Search results shall be displayed quickly.
- Priority: Medium

#### NFR-02 Privacy
- Description: All communication between the app and the server shall be encrypted with TLS 1.2 or later. Member passwords shall never be shown on app screens or written to logs.
- Priority: High

#### NFR-03 Accessibility
- Description: All main screens shall be usable with a screen reader, and content shall not be cut off when the font size is increased to 200% in the system settings.
- Priority: Medium

#### NFR-04 Availability
- Description: The system shall maintain a monthly availability of at least 99.5% during library opening hours (09:00 to 22:00).
- Priority: Medium
