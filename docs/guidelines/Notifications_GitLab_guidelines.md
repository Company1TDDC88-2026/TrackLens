# GitLab – Notifications

## 1. Codeowner

If you are listed as a **Code Owner** in `CODEOWNERS`, configure your GitLab notifications so you are notified when a Merge Request (MR) changes files you own.

This is important for the majority of people in this project so spread the information about these guidelines to the rest of the company.

### 1. Check that you are a Code Owner

Check `CODEOWNERS` (Placed in the root of the repoistory) and make sure your GitLab username is listed for the relevant folder or files, if not skip to step .

Example:

    /src/ @johhu973 @hugwa027 @erand459

This means these users are Code Owners for changes under `/src/`.

### 2. Open Notification Settings

In GitLab, go to:

**Avatar (the profile picture up in the right corner) → Preferences → Notifications**

Check the notification level for the project.

Select **Custom** and make sure **Merge request you're eligible to approve is created** is enabled.

### 3. Example

If `CODEOWNERS` contains:

    /src/ @johhu973

and an MR changes:

    /src/example.ts

GitLab should identify `@johhu973` as the Code Owner.

If Code Owner approval is enabled for the target branch and the user has the appropriate notification settings, GitLab can send an approval request/notification for the MR.

> **Note:** `CODEOWNERS` defines who owns files. Notification settings define how you are notified. Both need to be configured correctly.

## 3. Developer

### 1. Open Notification Settings

In GitLab, go to:

**Avatar (the profile picture up in the right corner) → Preferences → Notifications**

### 2. Recommended GitLab Notification Settings

To stay informed about your assigned work without receiving unnecessary notifications, enable the following custom notifications:

### Issues

✅ Comment is added

✅ Issue is reassigned

### Merge Requests

✅ Merge request is created

✅ Merge request is merged

✅ Merge request receives a push

✅ Merge request reviewers are changed

✅ Merge request you're eligible to approve is created

### Pipelines

✅ Pipeline fails

### Optional

You may also enable additional notifications if you wish to follow more project activity, but the settings above are the minimum recommended configuration for developers.

These notifications ensure that you are informed when:

- Feedback is provided.

- A review is requested.

- A Merge Request changes.

- Your code is merged.

- A pipeline fails and requires attention.