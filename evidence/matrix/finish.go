package main
import ("os";"time";"fmt")
func main(){
 if len(os.Args)>1 && os.Args[1]=="finish"{
  if err:=os.WriteFile("/done",[]byte("ok"),0644);err!=nil{panic(err)}
  return
 }
 fmt.Println("waiting for finish")
 for { if _,err:=os.Stat("/done");err==nil{fmt.Println("done");return};time.Sleep(200*time.Millisecond) }
}
