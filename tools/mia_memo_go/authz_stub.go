//go:build !mia_school

package main

// 일반 배포판에는 이 승인 체계를 적용하지 않는다(학교 공용 컴퓨터용 제한이라서) —
// authz.go 와 같은 이름의 함수를 그냥 항상 통과시키는 것으로 둔다.

func verifyDeployment() error              { return nil }
func verifyLetterFormat(_ string) error    { return nil }
